# temp_ui: behaviour

What the temp UI's page does, as you see it: the window, the cards, the Manual | Auto toggle, the mic button, snips, usage and Reset. Back to its [overview](README.md). How it is built (its routes, the commands it sends, the events it hears, its classes and limits) is on [Architecture](architecture.md); where it sits among the processes is in the [agent runtime](../../../../../docs/agents/runtime.md#what-runs).

> **Temporary.** A throwaway stand-in until a real **UI handler** and its UI configurations are designed, in a conversation of their own (an [open decision](../../../../../docs/architecture/decisions.md#open-decisions)). Kept small so it's easy to throw away; don't build on it.

The `temp_ui` module serves a local web page at `http://127.0.0.1:8765/`, with one tab per agent. In each tab: the **worker's** activity on the left (its text, tool calls, task updates, and an idle / working badge: working while the agent is active, idle otherwise, also when it has asked you something), the **Talker** conversation on the right (with an input box). Terminal 1 still works alongside it; type `exit` there to quit.

It opens in its own window, with no tabs or address bar, separate from your normal Edge. Set `[modules.temp_ui] window` to `"browser"` for a normal tab, or `"none"` to open nothing. Closing the window doesn't stop the app.

- **Permission requests** show in the Talker pane, in line with the conversation, as a card with **Allow** / **Deny**. A card for one agent messaging another has **Allow once** / **Always allow** / **Deny**. Answering the Talker in words instead settles the card too. The worker pane only logs the request and its answer, with no buttons.
- **Permission mode toggle (a stand-in):**
  - `<agent>: Manual | Auto` in the Talker pane's header sets what the agent of the tab you're in may do. Each tab's button shows its own agent's mode.
  - Its tooltip marks it as a stand-in until the control panel or chat window.
  - Switching to Auto first shows a confirm dialog naming the agent: full permissions except `git push`, it pauses before risky steps on its own judgment only, and this is not a guarantee. Switching back to Manual is one click.
  - While Auto is on, the Talker pane's header turns amber and reads "<agent>: AUTO, no permission prompts", and the worker pane shows an `AUTO` tag; a switch that waits says "(from the next task)".
  - Each switch is logged as a note line in both panes of that agent's tab.
- **Risky-step card:** in Auto, when the worker pauses before a risky step, the Talker pane shows an amber card, "⚠ Risky step, paused: …", with **Go ahead** / **Don't**. The buttons do the same as typing "Go ahead" or "Don't do it". The worker pane logs "paused: risky step".
- **Logs** button in the header opens the current session's log folder in Explorer, or `logs/` before your first message, when the folder doesn't exist yet.
- **Relaunch, one window:** after the app is relaunched you get one fresh window, and the old one closes. In a normal browser tab, which the page can't close, the old page says the session ended instead. A network drop only clears the page and replays the history. The app also closes its window when it stops.
- **Replay:** a refresh or reconnect brings back the recent worker lines and each tab's recent chat, so it loses nothing recent. Nothing is saved across a relaunch.
- **Open in viewer:** an HTML file path in a Talker message gets an **Open in viewer** button under it. Clicking it opens the page in the HTML viewer, which is turned on if it's off: the viewer window comes to the front, or opens again if you closed it. With no page viewer at all, the button says "No page viewer is on". A bare file name resolves against the app's folder, which is why the Talker always writes full paths.
- **Mic button** (voice in), next to Send:
  - **Start and stop.** A click starts listening, the next click stops.
  - **Where the text goes.** The final text goes to the tab you pressed stop in, even if you switch tabs while it's being cleaned. A stop by a long silence goes to the tab in focus when the text arrives. Your spoken message appears in the chat as your own, marked "spoken".
  - **The button shows the mic's state:** pulsing while *starting*, red while *listening*, an amber crossed-out mic when *dropped*.
  - **Live text.** A grey line above the input shows the live text. With [two passes](../../voice_in/docs/voice-service.md#two-passes-live-text-cleaned-piece-by-piece) the cleaned start is in normal text and the rough rest dimmed.
  - **Finishing.** After you stop, the button pulses (*finishing*, clicks ignored, the ✕ still there) with "cleaning up…" after the line until the text is sent.
  - **No live text.** With an engine that gives none (whisper) or `live_text = false`, the line says "Listening… text appears when you stop" and the text arrives on send.
  - **Dropped mic.** The line says "⦸ Mic dropped, waiting 12 s for it to come back · 8 words so far", counting down.
  - **Failed.** The line says "Mic: " and the reason, until the next click.
  - **Clear (✕).** While the mic is *listening* or *dropped*, a small ✕ before it clears: what was heard is thrown away (nothing reaches the Talker), the grey line empties, and the mic carries on in a new session.
  - **Voice input off.** When `voice_in` is off, starting, reloading or failed, the mic is crossed out and not clickable, with the reason as its title and in the grey line ("voice input is off").
  - **Voice app not running.** The mic is crossed out but clickable, to try starting it again.
- **Snips:** a snip from the HTML viewer shows as a thumbnail above the input until your next message, which takes it to the Talker. Up to 3; × drops one. Send works with only a snip, and the sent snips stay in your message's bubble. An image pasted into the chat box (Ctrl+V) becomes a snip the same way.
- **Usage and Reset:**
  - The header shows the selected tab's worker and Talker side by side, live: `Worker context 145k · Talker context 24k · Used 2.7M`, where Used is that pair's tokens since launch, with their sub-agents. Clicking another tab switches all three to that agent's pair.
  - Tokens only, no money figure. Context turns amber from 100k; hovering explains context and used.
  - Each pane's **Reset** button resets that side. The Talker starts fresh but keeps its last few exchanges; the worker resets at once when idle, or writes a handoff and carries on fresh mid-task.
