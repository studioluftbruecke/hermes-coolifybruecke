# Changelog

## 0.3.3

Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads. Then switch the
plugin's agent half off and on in **Capabilities → Plugins**.

- When the build log of a failed deploy cannot be read, the page now says the real reason and what to
  do next. Until now it always said that no token may read build logs, also when Coolify was not
  reachable, rejected the token, limited the requests, did not find the deployment or had no log for it.
- A 404 from a proxy in front of a stopped Coolify counts as "not reachable" now. Until now it
  read as if Coolify had answered that the app or deployment does not exist.
- The Coolify URL may no longer hold a user name or password. Such a URL did not work in nearly every setup, and
  the error text repeated the password.
- A **Try again** button beside that reason reads the log again. Pasting a log stays possible.
- Hermes names the same reason and next step in the chat, instead of always asking for a pasted log.
- The README shows the current pages.

## 0.3.2

Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads. Then switch the
plugin's agent half off and on in **Capabilities → Plugins**. If the page still behaves as before,
restart Hermes once.

- A failed read of Coolify is no longer taken for good news. The alert job does not send "Recovered"
  for something it could not check, nor the same alert again afterwards. The overview, the summary row
  and the status-bar chip say what could not be checked instead of giving the all-clear.
- That also holds when the read-only token stops working beside a limited API token, and when the token
  in use sees less than before: the alert job names the open problems it can no longer check.
- While Coolify does not give the project and environment names, the Apps list shows those apps under
  "environment unknown" instead of leaving them out.
- When the same read fails in two alert runs in a row, the alert job says so once: "Could not check
  apps", and later "Checked again: apps".
- The summary row counts running apps and names the stopped ones. Stopped apps counted as healthy.
- In the Apps list each environment header now belongs to the rows below it: a line and space above it,
  none below. It names its unit ("staging · 10 apps") and has a tooltip. The headers of Services and
  databases and of Pipelines look the same.
- A server without metrics now says which switch is off in Coolify. The page said "Sentinel is off"
  also when Sentinel was running and only Metrics was off. The overview, the `@coolify:server/`
  reference and the capability report say the same.
- The page's server code follows an update without a Hermes restart. Until now the page could keep
  running the old code, fixes included, until Hermes restarted.
- Passwords and tokens in build logs are masked in more of the ways a log writes them: with colour
  codes in between, in quotes with a space inside, in a URL whose password holds an `@` or a slash
  (both at once in a database URL; in a web address only one of the two),
  as `'KEY' => 'value'` and as a Dockerfile's `ENV KEY value`.
- The environment variables that Coolify 4.0 to 4.3 writes into the build log as one base64 text are
  masked in the quoting Coolify uses there. Until now that text could reach the model. The same holds
  for the other known formats inside `bash -c '...'` and in JSON.
- One very long log line or commit message no longer freezes Hermes. A line over 4,000 characters is
  cut before it is searched, and what the cut leaves half visible is masked or dropped. A known failure after
  the cut is still recognised.
- A running or queued deployment now shows its **Cancel** button. It was missing from every row.
- "Allow for this session" or "Always" on a rollback now covers that one version only. A rollback to
  another version asks again. An "Always" you gave a rollback before this update no longer counts.
- Turns Hermes starts by itself (a background process, a delegation or a Kanban card finished) count as
  unattended, and so do their subagents: the agent's Coolify actions are refused there without a
  request to Coolify, and the agent asks you to confirm in a message.
- One version number everywhere. The README, the page's server half and the bundled skill still
  named older ones.

## 0.3.1

Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads.

- Alternating row tint and hover highlight across Coolifybrücke's tables (Apps, Services and
  databases, Pipelines, Latest deploys, deployment History, Quick actions and the bulk redeploy
  confirm list). Uses translucent theme-safe CSS (`color-mix` with `--ui-text-primary`) so rows
  scan cleanly in both dark and light themes without disturbing status dots or coloured action
  buttons; per-environment groups and filtered results re-index cleanly.

## 0.3.0

Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads.

- **Breaking:** the agent tool `coolify_cockpit` is gone, with no alias. Prompts, skills and
  scheduled jobs that name it get "unknown tool" until they say `coolify_layout`.
- **Breaking, for Coolify Cockpit 0.1.0 only:** the plugin no longer copies 0.1.0's layout and
  notebook from `plugin-data/coolify-cockpit/` on first use. Anyone still on 0.1.0 copies the two
  files once by hand (README, "Upgrading from Coolify Cockpit 0.1.0").
- Which server each app runs on. Every application, service and database in the snapshot carries
  the name of its server (taken from Coolify's own resource lists, so no extra request).
- `coolify_overview server=node-1` answers "which apps run on node-1?" in one call: right after
  NEEDS YOU comes the complete list of that server's resources, one line per project and
  environment. A name, a uuid or a part of a name that fits one server works; a part that fits
  several, or no server, names the servers and filters nothing. NEEDS YOU, the servers and the
  deploy sections narrow to that server too. Resources whose server Coolify did not name are left
  out with a count and the reason.
- With more than one server, the overview's project groups end with `@ <server>`, and
  `@coolify:server/<name>` says how many resources run there and lists them.
  `@coolify:<resource>` names its server.
- The Apps widget names the server on each row and gets a server switch next to the environment
  switch, both only when there is more than one server. A new `server` setting pins a widget to
  one server (in the Edit view, and through `coolify_layout`).
- Each Servers card says how many resources run on that server.
- "Cockpit" is gone from the plugin's wording: the page, the chat tab ("Coolifybrücke"), the chat
  widget ("Coolifybrücke chat"), the status-bar chip, the settings, the tool descriptions, the
  bundled skill and the docs all say Coolifybrücke. The tagline is "Coolifybrücke · for Coolify".
- The agent tool `coolify_cockpit` is now `coolify_layout`: same operations, same `layout.json`.
- Entries the plugin writes into `COOLIFY.md` itself are signed `coolifybruecke`. Older entries
  signed `cockpit` stay as they are and still read.

## 0.2.8

Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads.

- The page opens one app from a link: `/coolifybruecke?app=<uuid>` expands that app's row with its
  deployment history and scrolls it into view. Other plugins can link here (WPBrücke's site card).

- The Apps view's action buttons carry their action's colour, so a row reads before it is read:
  Deploy blue, Stop red, Start green, Roll back amber, Cancel red. Each is a soft tint with a
  hairline of the same colour; the label is mixed toward the page's text colour, so it stays above
  WCAG AA contrast on that fill in light and dark. Restart and Ask stay neutral: routine, no state
  change. Pinned actions and the "Redeploy N apps with changed env" button wear the same colours,
  and the pipeline lines' Deploy button is toned without a fill.

## 0.2.7

Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads.

- Apps rows get Stop and Start buttons, shown by the resource's state: Stop while it runs, Start
  while it is stopped, neither while the state is unknown (start on a running app would queue a
  full redeploy, and start hides while a deployment of the stopped app is in flight). New layouts
  get all four row buttons; a stored layout keeps the buttons it saved, and the Edit UI lists Stop
  and Start. Every click keeps its confirm, and Stop always sends `docker_cleanup=false`.
- A deliberately stopped app reads `exited:unhealthy`; its dot showed a health warning instead of
  the stopped colour.
- An invalid `protected_environments` value, including `false` and `off`, keeps `production`
  protected and produces a setup warning.
- A malformed deployment id is refused before any HTTP request.
- A reset or timeout while a request body is being written counts as possibly sent. Only a failure
  proven to precede the request counts as unsent.
- A remote plain-HTTP Coolify address warns that tokens travel without encryption. Local development
  addresses keep working without that warning.

## 0.2.6

Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads.

- New setting "Show in status bar" (on by default): off hides the Coolify chip in Desktop's status
  bar. The chip is also listed as "Coolifybrücke" in the bar's right-click menu, and a chip that
  fails to render no longer affects the rest of the bar.

## 0.2.5

A review round on security and correctness before the catalog's next review. Update both halves: the plugin where Hermes runs and the one Hermes Desktop loads.

- Requests to Coolify and requests carrying the git host token never follow a redirect: a Coolify
  address behind a login proxy now fails with an error naming where it pointed, and no token is
  ever sent to another host. A token-less read of a public repository still follows a redirect on
  the same host (a renamed repository).
- A Coolify token holding a line break (a paste across a wrap) is refused by its setting's name and
  never printed; unexpected errors report only their type.
- A login page answering in place of Coolify is an error, never "all rights held" or an all-clear;
  the alert job reports it as an outage instead of a recovery. The token check also reads no right
  from an empty answer, 204 or `{}`: Coolify answers the check's made-up id with 404 or 403.
- When Hermes cannot say whether a person is present, agent actions are refused with one sentence
  instead of reaching Hermes' auto-approval.
- Commit messages reach the agent as a masked, quoted first line marked as data.
- Pasted logs, notes and commit messages also mask `APP_KEY`, `*_MASTER_KEY`, `JWT_KEY` and other
  `*_KEY` values, and go through Hermes' own redactor as a second pass.
- The settings page's alert status starts at most one `hermes cron list` per minute (new file
  `cron-list.json`).
- A deployment id that is not id-shaped is refused before any request.
- Notes that are not text, and a layout version that is not a whole number, are refused as invalid.
- An emptied "Protected environments" field keeps `production` protected.
- The README says what "Always" on an approval prompt keeps allowing; the guide no longer says the
  0.1.0 setting names keep working.
- The page's routes in a plugin host read the profile's secrets through Hermes at most every 2
  seconds (and on Check again) instead of for every secret on every request, and never open or
  inspect `.env` themselves.
- Enter on the Cancel button of an action's confirm no longer sends the action.
- A send that fails, or fails halfway through "Redeploy N apps", no longer leaves the confirm armed: the page follows what was sent, says when a request may have run, and Check again plans only what was not sent.
- A failed action says whether its request reached Coolify. A refused connection, a redirect, a login page or a proxy's refusal in front of Coolify answers `sent: false`, and the page says the request did not run; only an answer from Coolify, or a connection that broke after the request left, may have run.
- Links from Coolify open only when they are http or https, and only through Desktop; the page never opens a window itself. Where Desktop cannot open a link, a notice names the address to open in a browser.
- The status-bar chip no longer asks the backend every 4 seconds while the plugin is off or not set up in the profile: once a minute, and while the plugin is off from every 30 seconds up to every 5 minutes.
- Followed actions, an open confirm, the diagnosis, chat chips and the banner belong to their profile; switching profiles no longer polls the other profile's apps.
- The page and its settings page say so when the Desktop half and the Hermes half run different versions.
- Cancelling a deployment refreshes its app's open deployment history at once.
- "Redeploy 1 app" instead of "Redeploy 1 apps".
- The layout routes answer 400 for a version that is not a whole number, and the notebook route refuses text that is not a string.

## 0.2.4

A "Check again" button, and a cloud icon.

- **Check again** under the setup line (the Connection widget, the settings page and the setup
  steps). One click reads the settings again, so a token saved in the settings form after the page
  opened is used at once, then runs the connection and rights check anew and shows the result and
  when it ran. While it runs, the button spins and the line says "Checking…". Before, the page
  reused a check for up to 2 minutes, so a fix outside Hermes (a token's rights in Coolify, an
  allow-list in front of it) showed only after that.
- `GET /capabilities?refresh=true` is the button's route. Without it, the route shares one check
  for 2 minutes with the agent's tool, as before.
- While the URL or every token is missing, the settings page says what to add instead of an empty
  card.
- The sidebar row and the settings entry use the codicon `cloud` instead of `dashboard`. Desktop
  takes only its built-in codicons on both places (Hermes 0.23.1), so a drawn cloud is not possible.
- A click while the page's own capabilities request is still running (page load, the 5-minute poll,
  a focus refetch) now cancels that request and checks anew. Before, the click joined it and got
  the shared check.
- The settings page's connection card says "Turn on the plugin in this profile." while the Hermes
  half is off there, shows a placeholder while the settings load, and names the error when they
  fail to load. Before, all three showed an empty card ("Coolify ?").
- A stored URL that is not valid is named on the setup line ("Not set up: the Coolify URL must
  start with http:// or https:// and name a host. Fix it in the plugin settings."), instead of
  "add the Coolify URL".
- "Checked N s ago" counts up every 15 seconds while the line is open.
- A click on **Check again** within 10 seconds of the last check answers from that check. One
  check costs about 50 Coolify requests, and Coolify allows 200 per minute per user. The agent's
  `coolify_capabilities` with `refresh` still checks at once.

## 0.2.3

Alerts use Hermes' public cron command (catalog review).

- `hermes coolifybruecke alerts on`, `alerts off`, `alerts status` and the Alerts card read and
  change the alert job through `hermes cron list --all`, `hermes cron create` and
  `hermes cron remove`, for the same profile. They no longer import Hermes' scheduler module,
  which is not part of the plugin API and can change in any Hermes update. The job itself is the
  same: no model turn, the script `coolifybruecke-alerts.py`, the name "Coolifybrücke alerts".
- When Hermes refuses the change (a schedule it does not understand, for example), `alerts on`
  prints Hermes' reason and exits with 1 instead of a Python traceback.
- A test runs the three commands against the installed `hermes`, so a changed output format
  fails the plugin's tests instead of turning alerts off without a word.

## 0.2.2

A blocked connection no longer looks like a token without rights.

- When something in front of Coolify refuses the request (a proxy or firewall with an IP
  allow-list, Coolify's API switched off, or this machine outside Coolify's allowed IPs for the
  API), the page and the tools now say "Coolify could not be reached" with that reason. Before,
  every such 403 read as "No token holds read. To unlock it: give the token the read right", even
  for a token that holds every right.
- A 403 from Coolify's own rights check ("Missing required permissions: ...") still names the
  missing right, as before.
- Page cards say "Not available: <reason>" (they said "Not available with this token setup", which
  was wrong whenever the reason was not the token).

## 0.2.1 (2026-11-11)

The sidebar row gets a switch and a position.

- **Settings → Plugins → Coolifybrücke** has a new section **Sidebar**: **Show in the sidebar**
  hides or shows the Coolifybrücke row at once, and **Position** moves it (1 to 99, lower numbers
  sit higher; Kanban is 50). With the row hidden, open the page from the command palette:
  **Open Coolifybrücke**.
- The row sits at 54 by default, in one block with the other Studio Luftbrücke plugins below
  Kanban (it was 55).
- Both choices are kept by this Desktop, not by the Hermes backend. A second computer starts
  with the row shown at 54.
- The row's label stays "Coolifybrücke" and the chat tab stays "Cockpit".
- The setup step for a profile with the plugin off says "Switch on Coolifybrücke in Capabilities,
  Plugins." (it named the slug).

## 0.2.0 (2026-11-11)

Coolify Cockpit is now **Coolifybrücke**, so every Studio Luftbrücke plugin carries a
`<thing>brücke` name. Nothing else changes in what the plugin does.

- Plugin name and toolset `coolifybruecke` (was `coolify-cockpit`). The public repo is
  `github.com/studioluftbruecke/hermes-coolifybruecke`; the old URL redirects.
- Settings `COOLIFYBRUECKE_URL`, `COOLIFYBRUECKE_TOKEN`, `COOLIFYBRUECKE_READ_TOKEN` and
  `COOLIFYBRUECKE_GIT_TOKEN` (were `COOLIFY_COCKPIT_*`). The old names are not read: enter the URL
  and the tokens again under the new names.
- CLI `hermes coolifybruecke tick` and `hermes coolifybruecke alerts {on,off,status}` (was
  `hermes coolify-cockpit ...`). The alert job is named "Coolifybrücke alerts" and runs
  `coolifybruecke-alerts.py`. With alerts on, run `hermes coolifybruecke alerts on` once: it
  replaces the 0.1.0 job and deletes the old `coolify-cockpit-alerts.py`, so one job remains.
- Bundled skill `coolifybruecke:coolifybruecke` (was `coolify-cockpit:coolify-cockpit`). A morning
  digest made from the blueprint names the old skill: create it once more from the blueprint.
- The Desktop page opens at `/coolifybruecke`. The sidebar row, the page header and the settings
  title read "Coolifybrücke". The chat tab stays "Cockpit".
- The data folder moves to `plugin-data/coolifybruecke/`. On first use 0.2.0 copies each file of
  `plugin-data/coolify-cockpit/` that the new folder lacks (layout, notebook, alert state; not
  locks or caches) and leaves the old folder unchanged. This copy is removed in 0.3.0.
- The tool names stay: `coolify_capabilities`, `coolify_overview`, `coolify_deployments`,
  `coolify_diagnose`, `coolify_action`, `coolify_cockpit`, `coolify_notes`.

How to upgrade: README, "Upgrading from Coolify Cockpit 0.1.0".

## 0.1.0 (2026-11-11)

First public release, as Coolify Cockpit.
