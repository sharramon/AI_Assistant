# html_viewer: architecture

## Interface

| | |
|---|---|
| Menu | `viewer.open` (open a file in a tab), `viewer.highlight` (open it and highlight a quoted part), `viewer.tabs` (open files and highlights): [tools offered today](../../../../../docs/api/tools.md#tools-offered-today). The core links it and routes [`InvokeTool`](../../../../../docs/api/tools.md#invoketool) to it, checking the arguments first |
| Provides | [`IPageOpener`](../../../../../docs/api/modules.md#ipageopener) while it's on (`ctx.provide` at start, `withdraw` at stop): the page-opener slot the Talker, the workers' SHOW tags and temp_ui's Open in viewer button use, so no core module names this one. Its `open` runs the same code as `viewer.open` / `viewer.highlight` (`_PageOpener`). With `start_on_use = true`, the core turns it on when a caller finds no opener ([`StartProvider`](../../../../../docs/api/control.md#startprovider)) |
| Handles | nothing |
| Calls | nothing |
| Publishes | its named events `html_viewer.tabs_changed` and `html_viewer.clip` (a snip, image copied into the launch's log folder): [events](#events) |
| Listens to | nothing |
| To the app | the viewer's local HTTP API (module → app) and its event stream (app → module) |

## Events

Both are [`ModuleEvent`](../../../../../docs/api/messaging.md#moduleevent)s, published with `ctx.publish_named` and declared in the manifest's `publishes_named`. A listener subscribes by name (`ctx.subscribe_named`) and reads the plain JSON `data`, so no type of the viewer's is in the core's contracts, and a listener needs no import of this module.

| Name | When | Data | Heard by |
|------|------|------|----------|
| `html_viewer.tabs_changed` | the open tabs or highlights changed: a tab opened, closed or was switched to, a highlight added, cleared or dropped | `tabs` (the open files' full paths, in tab order), `active` (the one showing, or null), `highlights` (`[path, quoted text]` pairs) | `talker`: keeps the latest and tells it, as `[Viewer] open: ...; highlighted: ...`, with your next message |
| `html_viewer.clip` | you snipped part of a page | `id`, `image_path` (the PNG, in the launch's log folder, `snips/`), `file` (the page), `heading` (the nearest heading above the box, or null) | `talker`: up to `MAX_SNIPS` (3) sent as images with your next message; `temp_ui`: thumbnails above the input until then |

A snip dropped before it's sent (the × on its thumbnail) is the temp UI's own event, `temp_ui.clip_dropped`, and an image pasted into the chat box is `temp_ui.clip`, with the same data as `html_viewer.clip` ([temp_ui](../../temp_ui/docs/architecture.md)).

## Owns and launches

- **Launches the viewer app** on the first show request, through [`CompanionApp`](../../../../../docs/api/app_kit.md#companionapp) (`python -m html_viewer`, port 8766, ping `/api/ping`, quit `/api/quit`), and quits it when the module stops. The app is `app/html_viewer/` in this module's folder: the core puts that `app/` folder on the import path ([`add_app_folders`](../../../../../docs/api/core.md#loader)), and the launch passes it on as the first `PYTHONPATH` entry ([`launch_env`](../../../../../docs/api/app_kit.md#companionapp)). A viewer you started yourself is left running, and its tabs are followed from the module's start. **On a reload** the running viewer is handed to the new copy (its window and tabs stay; `CompanionHandover`), unless the viewer's own code changed: then it's quit, even one you started, and the next page shown launches the new code.
- **The app owns** the tabs, highlights, snips, editing and saving, including writing text edits back to a generated page's Markdown source (`generated` folders).

## Inner workings

```mermaid
classDiagram
    direction LR
    class HtmlViewerModule {
        <<thin module>>
        in module.py
        +show(path, front) Result
        +highlight(path, text, heading, front) Result
        +tabs() Result
        +export_state() the running viewer
        -_ensure_running()
        -_follow() starts the relay task
        -_relay() reads /api/events
        -_relay_snip(item) copies the PNG
    }
    class PageOpener {
        <<IPageOpener>>
        in module.py
        +open(path, quote, heading, front) Result
    }
    class CompanionHandover {
        in app_kit
        +app: CompanionApp
        +export()
        +stop()
    }
    class CompanionApp {
        in app_kit
        +ensure_running() bool
        +ping() bool
        +call(method, path, body) dict
        +events(path) stream
    }
    class ViewerServer {
        <<viewer app>>
        in app/html_viewer/viewer.py
        HTTP API · event stream · the window
    }
    PageOpener --> HtmlViewerModule : show · highlight
    HtmlViewerModule --> CompanionHandover
    CompanionHandover --> CompanionApp
    CompanionApp ..> ViewerServer : python -m html_viewer · HTTP
```

In the diagram, `PageOpener` is the code's `_PageOpener`: the leading underscore is left out of a class's name there.

```mermaid
flowchart LR
    Talker["<b>Talker</b><br/>SHOW tags"]
    Main["<b>Main Assistant</b><br/>SHOW lines (SessionTaskAgent)"]
    UI["temp UI<br/>Open in viewer"]
    Core["<b>core</b><br/>StartProvider · start on use"]
    subgraph HV["html_viewer (thin module)"]
        Tools["tools<br/>open · highlight · tabs"]
        Opener["IPageOpener<br/>(_PageOpener)"]
        Relay["event relay<br/>(_relay)"]
    end
    subgraph App["viewer app (own program, port 8766)"]
        Api["HTTP API"]
        State["state: tabs,<br/>highlights, snips"]
        View["view (Edge window)"]
        Stream["event stream"]
    end

    Talker -- "IPageOpener.open" --> Opener
    UI -- "IPageOpener.open" --> Opener
    Main -- "IPageOpener.open" --> Opener
    Talker -. "none on: StartProvider" .-> Core
    Core -- "turns it on if off" --> HV
    Opener --> Tools
    Tools -- "launch (CompanionApp)<br/>calls" --> Api
    Api --> State --> View
    State --> Stream --> Relay
    Relay -- "html_viewer.tabs_changed · html_viewer.clip" --> Talker
    Relay -- "html_viewer.clip" --> UI
```

What each tool calls in the app:

| Tool | App call | Result |
|------|----------|--------|
| `viewer.open(path, front)` | `POST /api/open` `{"path", "front"}`, after `ensure_running` | the app's answer (`tab`, `path`, `reloaded`); `invalid_arguments` if the file doesn't exist; `failed`, retryable, if the viewer isn't available |
| `viewer.highlight(path, text, heading, front)` | `POST /api/highlight` | `tab`, `path`, `found`, `matches`; `found` false when the text isn't on the page (the file is open, nothing marked) |
| `viewer.tabs()` | `GET /api/tabs`, only if the viewer answers its ping | per tab `path`, `active`, `unsaved`, `highlights` (the quoted texts); an empty list when the viewer isn't running |

- **The relay** (`_relay`, one task named `html_viewer:relay`) reads `/api/events`. A `tabs` item becomes `html_viewer.tabs_changed`, published only when the tabs, the active one or the highlights differ from the last one sent. A `snip` item's PNG is copied into `<launch log folder>/snips/` and published as `html_viewer.clip` (if the copy fails, with the viewer's own temporary path). The other items (`reload`, `changed`) are for the page only.
- **Paths** are resolved to full paths in the module before they reach the app.

The app is built as state, commands and a view ([architecture](viewer-app.md#architecture-state-commands-view)); the module only translates between the core's messages and the app's API.
