# HTML viewer

> **Status: built, its own app.** Tabs, double-click to edit, save, undo; write-back to Markdown, highlights, and snip. It's a standalone app (`app/html_viewer/` in the module's folder) that the main app launches through the thin `html_viewer` module. The code as it is: [As built](#as-built-v1). Highlight-to-ask is not built.

**Asked:** "A html viewer. Whenever you want me to view a html file for these edits, I want you to give me a link in the talker chat I can click on. The module itself is a html viewer that can take any html and I can view it." Then: any HTML, especially flowcharts and diagrams like our docs; tabs, with a running tally of what's open that the Talker knows; the assistant scrolls to and highlights what it wants to talk about; you snip a region as an image or highlight part of a page and hand it to the assistant.

**Why:** the assistant makes and edits HTML (the docs, diagrams, change notes). Without a viewer you have to find the file and open it yourself, and the assistant doesn't know what you're looking at.

**What it touches:**
- The viewer app `src/assistant/modules/html_viewer/app/html_viewer/` (`viewer.py`, `document.py`, `markdown_source.py`, `highlight.py`, `snip.py`, `page.html`, with its window from the shared `app_kit.window`), which doesn't import the assistant.
- The thin module `src/assistant/modules/html_viewer/module.py`, with its defaults in its `module.toml`.
- Events: the module's named events `html_viewer.tabs_changed` and `html_viewer.clip` ([events](architecture.md#events)), and the temp UI's `temp_ui.clip_dropped`.
- `talker` (the `<<SHOW: ...>>` tag, the open-tabs tally, snips with your next message) and `main_assistant` (its prompt).
- `temp_ui` (the "Open in viewer" button; snip thumbnails above the input).
- Docs: [runtime](../../../../../docs/agents/runtime.md), the [API](../../../../../docs/api/README.md), the [overview](../../../../../docs/architecture/README.md#parts), [decisions](../../../../../docs/architecture/decisions.md).

## Scope

| | What |
|---|---|
| **Built: the base viewer** | Open any HTML file in a tab of one viewer window. The Talker's message shows an "Open in viewer" button in the chat; you click it and the file opens in a new tab (or the viewer window opens first). Tabs can be closed and switched. The viewer keeps the list of open tabs, and the Talker sees it. Diagrams work as in `docs/html` (Mermaid, the click-to-zoom view) |
| **Built: editing** | Double-click to edit a text block, undo (Ctrl+Z and a button), save |
| **Built: write-back, highlight, snip** | **Write-back to Markdown for built pages:** saving a text edit in a page built from Markdown writes it into the source Markdown too, matched by text. Converting a whole HTML page back to Markdown is rejected because it rewrites the whole file and loses detail. **Highlight:** the assistant opens a page and highlights a quoted part; you clear it by clicking it. **Snip:** a button, then drag a box; Edge screenshots it, and the image goes to the Talker with your next message. See [As built](#as-built-v1) |
| **Not built, planned after the architecture is settled** | **Highlight to ask:** select text in a page, click "Ask about this", and the Talker gets the text, the file, and the nearest heading |
| **Later** | Highlights inside diagrams (Mermaid nodes); a label on a highlight; redo; opening Markdown files |

## Architecture: state, commands, view

The same split document editors and game editors like Unity's use: **data, commands, and view stay separate.** This section is the design; the classes that carry it today are under [As built (v1)](#as-built-v1).

- **Document state is the center.** It's the real data of an open file, like game state or a scene graph: the page's content, plus what's highlighted. The view only draws the state; it never owns it. In the code: `HtmlDocument` and `Tab`, in the viewer app's Python process.
- **Commands are the only way to change the state.** A command is a small object that says what to do and how to reverse it, like a recorded input. "Replace this paragraph's text" is one command. In the code: `EditText`, the only command so far.
- **Tools turn your clicks and selection into commands or read-only actions.** Two kinds:
  - **Viewer tools** only read: snip is built (it sends an event to the Talker and never changes the state); highlight-to-ask is planned.
  - **Edit tools** change the document: double-click to edit is the first. They only ever produce commands.
  - In the code the tools are functions in `page.html` (`startEdit`, `startSnip`, `undo`, `save`); there is no base `Tool` class yet. One comes when a second edit tool does.
- **Undo history is a stack of commands**, one per tab (`Tab.undo`). Ctrl+Z and the Undo button both pop it, so they can't disagree. Any edit tool added later gets undo for free.
- **Anchors are part of the state.** An anchor is a stable reference to a spot. For edits it's the element's id (`data-hv-id`); for a highlight it's the quoted text plus an optional heading.
- **Saving is serialization**, like a save game. A **document handler** per file type loads the file into state and writes the state back: HTML is built (`HtmlHandler`), Markdown is later. Each handler declares what it supports (`render`, `anchor`, `edit`, `save`); the tab's `supports` list goes to the page with the tab.
- **Undo history lives in memory only**, for as long as the tab is open. Saving doesn't clear it, so undo still works after a save. A reload from disk does clear it. Redo, later, is cheap: it uses the same stack.
- **No permanent backups.** As a safety net, each open tab keeps one temporary copy of the file as it was when opened (or last reloaded), deleted when the tab closes.

```mermaid
flowchart LR
    User(["<b>You</b><br/>click · drag · double-click"])
    subgraph Tools["Tools (functions in page.html)"]
        VT["<b>Viewer tools</b><br/>snip (built)<br/>highlight-to-ask (planned)"]
        ET["<b>Edit tools</b><br/>double-click to edit"]
    end
    Cmd["<b>Commands</b><br/>EditText: what to do + how to reverse it"]
    State["<b>Document state</b><br/>HtmlDocument in a Tab<br/>content · highlights"]
    View["<b>View</b><br/>page.html draws the state"]
    Undo["<b>Undo history</b><br/>Tab.undo, a stack of commands<br/>Ctrl+Z · Undo button pop it"]
    Handler["<b>Document handler</b><br/>HtmlHandler<br/>render · anchor · edit · save"]
    Disk["<b>File on disk</b><br/>+ temp copy of the original while the tab is open"]
    Talker["<b>Talker</b>"]

    User --> VT
    User --> ET
    ET -- "POST /api/edit" --> Cmd
    Cmd --> State
    Cmd --> Undo
    State --> View
    View --> User
    State --> Handler
    Handler --> Disk
    VT -- "snip event, through the html_viewer module" --> Talker
```

**Generated pages.** Pages in `docs/html` and `docs/html-next-steps` are generated from the Markdown, and a rebuild overwrites them. The viewer lets you edit and save them, and saving writes your text edits back into the page's Markdown source, so a rebuild keeps them. Edits it can't place in the Markdown get a warning first that the next rebuild will overwrite them (see [As built](#as-built-v1)).

## How it fits the design

- **Its own app, with a thin module in the main app** (see [decisions](../../../../../docs/architecture/decisions.md#decided)). The viewer is a standalone app (`app/html_viewer/` in its module's folder, `python -m html_viewer`) that doesn't import the assistant. The hooks go both ways: the main app calls its local HTTP API (open, highlight, tabs), and reads its event stream (tabs and highlights, snips). A thin `html_viewer` module in the main app starts it on the first show request, turns its events into app events, and stops it when the app shuts down. If you started the viewer yourself, the app connects to it and leaves it running.
- **An ordinary tool module, not an agent** ([agents](../../../../../docs/architecture/agents.md): "browser, file, or 3D services can stay ordinary tool modules"). It's also one of the "very different modules" [decisions](../../../../../docs/architecture/decisions.md#deliberately-deferred) waits for before adding machinery. When the [UI handler](../../../../../docs/architecture/decisions.md#open-decisions) is designed, the viewer becomes one of its UIs. Until then it stands alone, so throwing away `temp_ui` doesn't touch it.
- **Has a [`Menu`](../../../../../docs/api/modules.md#menu), called with [`InvokeTool`](../../../../../docs/api/tools.md#invoketool) or through the agents' door,** instead of new commands. Tools: `viewer.open(path, front?)` opens the file in a tab (starting the viewer if needed); `viewer.highlight(path, text, heading?, front?)` opens it and highlights a quoted part; `viewer.tabs()` lists what's open and its highlights.
- **Its own named events, only for what's new:** `html_viewer.tabs_changed` (`tabs`, `active`, `highlights`) when a tab or a highlight changes, and `html_viewer.clip` (`id`, `image_path`, `file`, `heading`) for a snip; the temp UI's `temp_ui.clip_dropped` (`id`) when you drop one before sending. Listeners hear them by name ([events](architecture.md#events)).

```mermaid
sequenceDiagram
    actor You
    participant U as temp_ui (chat)
    participant T as talker
    participant V as html_viewer module
    participant P as viewer app
    T->>U: ResponseReady: "... docs/html/agents/runtime.html ..."
    Note over U: an HTML path: an Open in viewer button
    You->>U: click Open in viewer (POST /open-in-viewer)
    U->>V: IPageOpener.open(path, front=True) (open_page, none on: StartProvider first)
    V->>P: CompanionApp.ensure_running: start it, if it isn't running
    V->>P: POST /api/open {path, front: true}
    P-->>You: the file in a tab, the window in front (opened if none is showing)
    P-->>V: event stream /api/events: tabs
    V->>T: html_viewer.tabs_changed
    T->>T: "[Viewer] open: ..." added before your next message
```

- **The Main Assistant** writes `<<SHOW: path>>` on its own line, or `<<SHOW: path | "quoted text" | heading>>` to highlight; its `SessionTaskAgent` reads the tag and opens the page with `show_page`, through the page-opener slot ([`IPageOpener`](../../../../../docs/api/modules.md#ipageopener), which this module provides), never naming this module or its tools (it can also call them through the door). The Talker uses the same tag, and the Open in viewer button the same slot (`open_page`).
- **Off at launch, on when used:** `html_viewer` isn't in `enabled`; it has `start_on_use = true`, so the first page opened (SHOW, Open in viewer, any `viewer.*` call) turns it on through the core ([start on use](../../../../../docs/api/core.md#dispatch_tool); for the SHOW tags and the button, by contract: [`StartProvider`](../../../../../docs/api/control.md#startprovider)), even if you turned it off. Both prompts say HTML files never open in the default browser.
- **To the front:** your click on Open in viewer sends `front: true`. The viewer finds its Edge window (`raise_window` in [`app_kit.window`](../../../../../docs/api/app_kit.md#window), Windows only, ctypes), restores it if minimized, and brings it to the front, borrowing the input of the window in front (`AttachThreadInput`) because Windows keeps a background process from doing that. If the window is gone, it opens a new one at once. Pages an agent opens with SHOW don't take focus.
- **Full paths:** the Talker always writes an HTML file's full absolute path. The button can't find a bare file name: it would look for it in the app's folder.
- **The viewer app:** a standard-library HTTP server (`ThreadingHTTPServer`) on `127.0.0.1:8766` in its own process. It opens in an Edge app-mode window on its own profile. Each tab is an `<iframe>` served from the viewer's own address (same origin), so the edit tool and highlights can reach into the page.

## Opened from the chat

HTML files opened through the chat open in the viewer, never in your default browser.

| Who | How |
|-----|-----|
| You, in the chat | Click **Open in viewer** under an HTML path in a Talker message; the viewer comes to the front |
| The Talker | Writes the full absolute path, so the button shows and works. When you ask it to open a file now, `<<SHOW: path>>` opens it, and `<<SHOW: path \| "quoted text" \| heading>>` highlights a part. The tag is stripped from the reply, so the Talker's `split_tags` adds its path back if the reply doesn't have it, and the button still shows |
| The Main Assistant | Writes the same `<<SHOW: ...>>` forms on their own line ([How it fits the design](#how-it-fits-the-design)) |

**What the Talker hears back.** It doesn't take a turn for a tab change or a snip: it hears `[Viewer] open: <paths>; highlighted: ...` before your next message, and gets waiting snips as images with that message, each with a `[Viewer] snip from <file>, near "<heading>"` line, so "what is this?" is enough.

## Reuse: viewer and webview options

| Option | Fit | Verdict |
|--------|-----|---------|
| **Edge app window + our page** (what `temp_ui` does) | No new dependency; renders anything Edge does; tabs are a little custom HTML | **Used** |
| **pywebview** (BSD; WebView2 on Windows) | Native window with a Python ↔ JS bridge; tabs still custom; one more dependency | Later, if the window should feel like an app |
| **Electron / Tauri** | Full apps; a second toolchain | No |
| **mark.js** (MIT) | Highlighting text in a page | Not needed: a few lines of our own do it |
| **html2canvas / modern-screenshot** (MIT) | Snip inside the page; weak on some SVG and cross-origin images | Not used |
| **Edge DevTools protocol** (`Page.captureScreenshot`) | Pixel-exact snips of the viewer window; needs a debugging port on the viewer's own profile | **Used** for snip |
| **Hypothesis client** (BSD) | Full annotation tool | Too heavy for this |

No existing viewer combines tabs, an open-tabs list the app can read, and the hand-to-assistant features, so the shell is ours and the pieces inside are borrowed.

## File access and permissions

- **Any file, anywhere:** the viewer may read and save any file, with no per-folder restriction. Saving is your own action in the viewer, so it doesn't go through the [permissions handler](../../../../../docs/architecture/permissions.md).
- **Real paths in URLs:** a file is served at `/fs/<its full path>`, so a page's relative links, CSS, images, and scripts work as they do from disk. Short tokens per file were considered and dropped: with "any file, anywhere" decided they protected nothing, and they broke links between pages.
- Listens on `127.0.0.1` only (a non-local host is refused at start, `require_loopback`), and refuses other hosts and other origins with [`app_kit.local_guard`](../../../../../docs/api/app_kit.md#local_guard): it answers only requests addressed to it (the `Host` header), so a web page can't reach it by DNS tricks, and refuses a browser request from another site's page (its `Origin`) with 403; its own pages still work. Every POST must be JSON (415 otherwise), which a web page can't send to it without the browser asking first.
- Pages run their own scripts (the docs load Mermaid from a CDN), and same-origin tabs can reach the viewer's address. That's acceptable for your own files. Recommend keeping it that way and not opening web pages from the internet in it.
- **Snip's DevTools port (a known exposure):** the viewer's Edge window is started with `--remote-debugging-address=127.0.0.1 --remote-debugging-port=0` (`open_app_window(..., devtools=True)`), so it listens for DevTools on `127.0.0.1`, on a port Edge picks and writes to `DevToolsActivePort` in the viewer's profile folder. Any program on this PC could control that window through it, as with any local debugging port. It only ever shows the viewer. With `window = "browser"` or `"none"` no such port is opened, and snip says it needs the app window.

## Decided

1. **Its own app:** a standalone app and window with a local HTTP API and event stream as two-way hooks, launched by a thin `html_viewer` module in the main app (see [How it fits the design](#how-it-fits-the-design)).
2. **Files:** read and save any file anywhere; no per-folder restriction.
3. **In the chat:** an interactive "Open in viewer" button, not a plain link.
4. **Clicking a file that's already open:** switches to its tab, and reloads it if the file changed on disk.
5. **Highlight to ask:** wanted, but only after the architecture is settled; not in the base viewer. (Different from **highlight**, the assistant pointing at a part, which is built.)
6. **Generated pages:** editable; saving into `docs/html` or `docs/html-next-steps` writes text edits back to the Markdown source, matched by text, and warns about edits it can't place. The viewer doesn't rebuild the docs.
7. **Undo:** in memory only, one stack per tab; no permanent backups; one temporary copy of the original per open tab, deleted when the tab closes. Redo comes later.
8. **Window code:** one shared copy in [`app_kit.window`](../../../../../docs/api/app_kit.md#window), used by the viewer, `temp_ui` and `voice_notes` ([build it once](../../../../../docs/architecture/principles.md)); it also opens Edge's DevTools port for snip. The thin `html_viewer` module launches the viewer with [`CompanionApp`](../../../../../docs/api/app_kit.md#companionapp). SHOW tags are read by their writers' side (the Talker, and the worker's `SessionTaskAgent`) with [`agent_tags`](../../../../../docs/api/infra.md#agent_tags) and [`show_page`](../../../../../docs/api/infra.md#show_page), not by this module.
9. **HTML opened through the chat goes to the viewer**, never the default browser. The Talker writes the file's path and the chat shows an Open in viewer button; the Main Assistant writes `<<SHOW: path>>`, and its `SessionTaskAgent` opens it through `IPageOpener`, which turns the module on and starts the viewer if needed.
10. **Focus:** only your click on Open in viewer brings the viewer to the front. Pages an agent opens on its own stay in the background. Agents write full absolute paths, never bare names.
11. **Highlights:** the assistant quotes the page's words (plus an optional heading); several can be on a page and stay until you clear them; no labels; page text only, not inside diagrams.
12. **Snip:** Edge's own screenshot of the box (DevTools), so diagrams come out exactly; up to 3 snips wait for your next message; thumbnails above the chat input, each with an × to drop it.

## As built (v1)

Code: the app `src/assistant/modules/html_viewer/app/html_viewer/`; its window comes from `src/app_kit/window.py`; the thin module `src/assistant/modules/html_viewer/module.py`, built on `app_kit.CompanionApp`. Config: the module's `module.toml` (`host`, `port` 8766, `window`, `generated`, `start_timeout`, `start_on_use`), overridden by `[modules.html_viewer]`. Run the viewer alone with `python -m html_viewer [files...]` and its `app/` folder on `PYTHONPATH` ([by hand](README.md#running-the-viewer-app-by-hand)); there is no `html-viewer` script. It doesn't import the assistant; the module's own `tests/test_html_viewer.py` tests both.

| File | Holds |
|------|-------|
| `__main__.py` | runs `viewer.main()` |
| `viewer.py` | `ViewerServer` (state, HTTP API, events, the window), `Tab`, `ViewerError`, the request handler (`_handler`), `fs_url` / `fs_path`, `load_viewer_config`, `viewer_settings`, `main` |
| `document.py` | `HtmlDocument` (state), `EditText` (command), `HtmlHandler` (document handler), `handler_for`, `add_ids`, the `_Scanner` that finds each element |
| `markdown_source.py` | `find_source`, `MarkdownSource.write_back`, `blocks`, `plain`: writing edits back to the Markdown source |
| `highlight.py` | `count(source, quote, heading)`, `pattern`: finding a highlight's text |
| `snip.py` | `capture(profile, page_url, box)`, `SnipError`: the screenshot through Edge's DevTools port |
| `page.html` | the view: the tab bar, toolbar, iframes, the edit tool, marks, the snip overlay |

**Where state lives:** the document state, the undo stacks, and the highlights are in the viewer app (Python), one per tab. The page in the window is only the view: it draws the tabs and each tab's state, and sends your actions as commands. So undo and saving don't depend on the page, and they're tested without a browser.

```mermaid
classDiagram
    direction LR
    class HtmlViewerModule {
        <<thin module>>
        in the main app
        +show(path, front) Result
        +highlight(path, text, heading, front) Result
        +tabs() Result
        starts / stops the viewer
        relays tabs → html_viewer.tabs_changed
        relays snips → html_viewer.clip
    }
    class ViewerServer {
        <<viewer app>>
        in viewer.py
        +start() / stop()
        +open(path, front)
        +focus(tab) / close(tab) / reload(tab)
        +edit(tab, id, html)
        +undo(tab)
        +save(tab, confirm)
        +highlight(path, text, heading, front)
        +clear(tab, id)
        +snip(tab, box, heading)
        +tabs()
        +subscribe(page) / unsubscribe(q)
        +quit: Event
        -_tabs, _active, _subscribers
        -_write_back(tab, confirm)
        -_emit(item) / _emit_tabs()
        -_open_window(force)
    }
    class Tab {
        in viewer.py
        id, path, mtime
        copy: temp copy of the original
        doc, saved: HtmlDocument
        undo: list~EditText~
        dirty, touched
        highlights, focus
        +changes() old and new per edited element
        +info(active) dict
        +mark_saved()
        +recheck_highlights()
    }
    class HtmlDocument {
        <<document state>>
        in document.py
        source: text with element ids
        +text: the file's text, ids stripped
        +content(id)
        +replace_content(id, html)
    }
    class EditText {
        <<command>>
        in document.py
        element_id, old, new
        +do(doc)
        +undo(doc)
    }
    class HtmlHandler {
        <<document handler>>
        in document.py
        suffixes: .html, .htm
        supports: render, anchor, edit, save
        +load(path) HtmlDocument
        +save(doc, path)
    }
    class MarkdownSource {
        in markdown_source.py
        text
        +write_back(old_html, new_html) bool
    }
    class highlight {
        in highlight.py
        +count(source, quote, heading) int
    }
    class snip {
        in snip.py
        +capture(profile, page_url, box) bytes
    }
    HtmlViewerModule ..> ViewerServer : HTTP API · /api/events
    ViewerServer --> Tab : one per open file
    Tab --> HtmlDocument
    Tab --> EditText : undo stack
    Tab --> HtmlHandler
    EditText ..> HtmlDocument : changes
    ViewerServer ..> MarkdownSource : save in a generated folder
    ViewerServer ..> highlight : highlight · recheck
    ViewerServer ..> snip : snip
```

**The tab's state** (`Tab`):

| Field | What |
|-------|------|
| `id` | 8 hex characters, made when the tab opens |
| `path` | the file's full path |
| `handler`, `doc` | the document handler and the document state |
| `mtime` | the file's modification time when last loaded or saved; a different one means it changed elsewhere |
| `copy` | the temporary copy of the file as opened, in the viewer's temp folder; deleted when the tab closes |
| `undo` | the stack of `EditText` commands |
| `dirty` | unsaved edits |
| `touched`, `saved` | the elements edited or undone since the last save, and the state as last loaded or saved: what write-back compares |
| `highlights` | `{"id", "text", "heading"}` each; drawn, never saved |
| `focus` | the highlight to scroll to, `{"id", "n"}`; `n` counts requests |

**The commands** (the HTTP API; every POST needs `Content-Type: application/json` and answers `{"ok": true, ...}`, or `{"ok": false, "error"}` with 400):

| Call | Body | Does | Answer |
|------|------|------|--------|
| `GET /api/ping` | | says it's running | `{"app": "html_viewer"}` |
| `GET /api/tabs` | | the open tabs | `{"tabs": [...], "active"}`; per tab `id`, `path`, `name`, `src`, `active`, `dirty`, `supports`, `highlights`, `focus` |
| `GET /api/events` | | the event stream (below); `?client=page` marks the viewer's own page | Server-Sent Events |
| `GET /` | | the page (`page.html`) | |
| `GET /fs/<path>` | | a file; with `?tab=<id>`, that tab's document state (the view) | |
| `POST /api/open` | `{"path"}` or `{"fs"}` (a `/fs/...` URL path), `"front"` | `ViewerServer.open`: a new tab, or a switch to its tab (reloaded if the file changed and it has no unsaved edits); opens the window if none is showing | `tab`, `path`, `reloaded` |
| `POST /api/focus`, `/api/close`, `/api/reload` | `{"tab"}` | switch to, close, or reload a tab from disk (dropping its edits and undo) | |
| `POST /api/edit` | `{"tab", "id", "html"}` | an `EditText` command: replaces one element's content, pushes it on the undo stack | `id`, `html`, `dirty` |
| `POST /api/undo` | `{"tab"}` | pops and reverses the last command | `id`, `html`, `dirty`, or `empty` |
| `POST /api/save` | `{"tab", "confirm"}` | writes the file; in a `generated` folder the Markdown source first | `saved`; `warning` (not saved, ask again with `confirm`); `markdown`, `note` |
| `POST /api/highlight` | `{"path", "text", "heading", "front"}` | opens the file and adds the highlight to the tab's state | `tab`, `path`, `reloaded`, `found`, `matches`, `highlight` |
| `POST /api/clear` | `{"tab", "id"}` or `{"tab", "all": true}` | removes one highlight, or all of the tab's | |
| `POST /api/snip` | `{"tab", "x", "y", "width", "height", "heading"}` | a PNG of that box of the window (CSS pixels), saved in the viewer's temp folder | `id`, `path`, `file`, `heading` |
| `POST /api/quit` | | sets `ViewerServer.quit`; `main` then stops the server | |

**The events** (`/api/events`, one JSON object per `data:` line; a keep-alive comment every 15 s):

| `kind` | Sent when | Data | Read by |
|--------|-----------|------|---------|
| `tabs` | on connect, and after every change of the tabs, the active tab, a tab's `dirty` flag or its highlights | `tabs` (as `/api/tabs`), `active` | the page (redraws), the module (`html_viewer.tabs_changed`) |
| `reload` | a tab was loaded again from disk | `tab` | the page (reloads that iframe) |
| `changed` | an open file changed on disk while its tab has unsaved edits | `tab` | the page (offers "Reload (drop my edits)") |
| `snip` | a snip was taken | `id`, `path`, `file`, `heading` | the module (`html_viewer.clip`) |

Each subscriber has a queue of 1000 items; a full queue drops new items for that subscriber.

```mermaid
sequenceDiagram
    actor You
    participant Pg as page.html
    participant S as ViewerServer
    participant D as HtmlDocument
    participant F as file on disk
    You->>Pg: double-click a paragraph, type, Enter
    Pg->>S: POST /api/edit {tab, id, html}
    S->>D: EditText.do (replace_content)
    S->>S: push on Tab.undo, dirty, recheck highlights
    S-->>Pg: event tabs (dirty)
    You->>Pg: Ctrl+Z
    Pg->>S: POST /api/undo {tab}
    S->>D: EditText.undo
    You->>Pg: Save
    Pg->>S: POST /api/save {tab, confirm: false}
    alt in a generated folder
        S->>S: _write_back: find_source, MarkdownSource.write_back per change
        S-->>Pg: warning, if an edit can't be placed (then save again with confirm)
        S->>F: the Markdown source
    end
    S->>F: HtmlHandler.save (ids stripped)
    S-->>Pg: event tabs (not dirty)
```

- **Anchors:** loading a file gives every element an id (`data-hv-id`, `add_ids`) in the state. The view shows that state, so a double-click in the page names the element by its id, and an edit replaces only that element's content in the file's text. Saving strips the ids; everything you didn't edit is written back byte for byte (line endings, entities, scripts).
- **What double-click edits:** text blocks: paragraphs, headings, list items, table cells, and similar. Code blocks, Mermaid diagrams, SVG, and form fields aren't editable. Enter or clicking away keeps the edit; Esc drops it. An element closed implicitly in the file (a `<li>` without `</li>`) can't be edited.
- **Opening a file that's already open** switches to its tab, and reloads it if the file changed on disk. If the tab has unsaved edits, it doesn't reload; the page offers "Reload (drop my edits)" instead.
- **Only HTML files** (`.html`, `.htm`) open; anything else is refused with "The viewer opens HTML files only".
- **Links** in a page to another local HTML file open in a new viewer tab (`POST /api/open` with `fs`); links to the web open in a new window.
- **The window:** opens when a file is opened and no viewer page is showing (`window = "app"`: an Edge app window, 1200 by 900, on its own profile; `"browser"`: a tab; `"none"`: nothing). It doesn't open a second one within 15 s of the last, unless you asked for the front and the window is gone. Closing it doesn't close the tabs: they're still there, with their unsaved edits and undo, when it opens again. The Talker's tally still lists them while the window is closed. When the viewer stops, it closes the window it opened.
- **Write-back to Markdown** (`markdown_source.py`): saving a page in a `generated` folder first finds its source from the page's `<!-- Generated from docs/... -->` line (`find_source`). For each element edited or undone since the last save (`Tab.changes`), it looks for the one Markdown block (heading, paragraph, list item, table cell; code fences skipped) whose rendered text equals the element's old text, and replaces only the changed words in it, growing the match with unchanged text until it's unique. A change at the very start or end of a block goes at the block's edge. Then it writes the Markdown, then the HTML. No match, two matches (repeated table cells are common), or a change across bold or a link: that edit isn't written to the Markdown, and Save warns first, listing it. No source found: a warning that the next docs rebuild will overwrite the edit. The viewer doesn't rebuild the docs.
- **Highlights** (`highlight.py`, and `findQuote` in `page.html`, with the same rules): page text only (no scripts, styles, SVG, Mermaid); the quote's words in order, any whitespace between, case ignored; a heading narrows it to that heading's section and is ignored if no heading matches. The viewer app checks the quote is there (`found`, `matches`) and keeps the highlight in the tab's state; the page draws it as a blue `<mark>` with white text (`#2f5fa8`, readable on dark and light pages) over the first match and scrolls to the newest one (`focus` in the tab's state, so a window opened later still scrolls). The marks are never in the document: the edit tool removes them before an edit, and they're drawn again after. After an edit, undo, or reload, a highlight whose text is gone is dropped (`recheck_highlights`). Click a mark: **Clear** or **Clear all**. Double-click still edits.
- **Snip** (`snip.py`): **Snip** on the toolbar (or Ctrl+Shift+S) dims the tab; drag a box, Esc cancels. The page hides the overlay, then the viewer app asks Edge, through the window's DevTools port, for a screenshot of exactly that box (`Page.captureScreenshot` with a clip). The PNG goes to the viewer's temp folder and out as a `snip` event, with the nearest content heading above the box (sidebars and sticky bars skipped). The thin module copies it to the launch's log folder (`snips/`) and publishes `html_viewer.clip`. The Talker keeps up to 3 and sends them as images with your next message, each with a `[Viewer] snip from <file>, near "<heading>"` line. The temp UI shows them as thumbnails above the input, with an × (`temp_ui.clip_dropped`). Needs `window = "app"`; otherwise snip says why. A box under 2 pixels is refused.
- **Its own config:** `load_viewer_config` reads an optional `html_viewer.toml` beside the app (and its `.local.toml`) over the built-in defaults (`host` 127.0.0.1, `port` 8766, `window` app, `profile` empty, `generated` empty); the flags `--config`, `--host`, `--port`, `--window`, `--profile`, `--generated` go over that. When the module launches the viewer, it passes its own settings as flags.
- **Not built:** highlight-to-ask, highlights inside diagrams, redo, opening Markdown files.
