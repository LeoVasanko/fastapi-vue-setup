# Setup

**Setting up our development environment and generating a new project to get our application running.**

## Install tooling

We will use [Visual Studio Code](https://code.visualstudio.com/) as our editor, [uv](https://docs.astral.sh/uv/) for Python and [fnm](https://github.com/Schniz/fnm) for Node.js. If you already have a preferred editor or a recent Node installation, feel free to adapt the instructions to your setup.

<div class="setup-platform">
<div class="setup-platform-tabs" role="group" aria-label="Operating system">
  <label><input type="radio" name="setup-platform" id="setup-windows"> Windows</label>
  <label><input type="radio" name="setup-platform" id="setup-mac"> Mac</label>
  <label><input type="radio" name="setup-platform" id="setup-others" checked> Others</label>
</div>

::: setup-windows
#### Open Terminal from Start Menu and install the tools using the following command

```sh
winget install --scope user --exact astral-sh.uv Schniz.fnm Microsoft.VisualStudioCode
```
:::

::: setup-mac
Install [Homebrew](https://brew.sh/) if you don't already have it, following the instructions on its website.

#### Install the macOS tools

```sh
brew install uv fnm visual-studio-code
```
:::

::: setup-others
Install the following tools according to the instructions for your operating system:

- [Visual Studio Code](https://code.visualstudio.com/download)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [fnm](https://github.com/Schniz/fnm#installation)

On a Chromebook, [enable the Linux development environment](https://support.google.com/chromebook/answer/9145439) and install the Linux versions of these tools. See also the [VS Code guide for Chromebooks](https://code.visualstudio.com/blogs/2020/12/03/chromebook-get-started).
:::
</div>

<style>
.setup-platform {
  break-inside: avoid;
}

.setup-platform-tabs {
  display: flex;
  gap: 0.25em;
  border-bottom: 1px solid color-mix(in srgb, currentColor 25%, transparent);
  margin: 1.5em 0 1em;
}

.setup-platform-tabs label {
  position: relative;
  padding: 0.5em 1.25em;
  border-bottom: 3px solid transparent;
  margin-bottom: -1px;
  cursor: pointer;
  opacity: 0.65;
  transition: opacity 120ms, background-color 120ms;
}

.setup-platform-tabs label:hover {
  opacity: 1;
  background: color-mix(in srgb, currentColor 6%, transparent);
}

.setup-platform-tabs label:has(input:checked) {
  border-bottom-color: currentColor;
  background: color-mix(in srgb, currentColor 8%, transparent);
  opacity: 1;
}

.setup-platform-tabs label:has(input:focus-visible) {
  outline: 2px solid currentColor;
  outline-offset: -2px;
}

.setup-platform-tabs input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.setup-platform-tabs:has(#setup-windows:checked) ~ :is(.setup-mac, .setup-others),
.setup-platform-tabs:has(#setup-mac:checked) ~ :is(.setup-windows, .setup-others),
.setup-platform-tabs:has(#setup-others:checked) ~ :is(.setup-windows, .setup-mac) {
  display: none;
}
</style>

<script>
(() => {
  const platform = navigator.userAgentData?.platform || navigator.platform || ''
  const mobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)
    || (/Mac/i.test(platform) && navigator.maxTouchPoints > 1)

  const selected = mobile ? 'others'
    : /Win/i.test(platform) ? 'windows'
    : /Mac/i.test(platform) ? 'mac'
    : 'others'

  const input = document.getElementById(`setup-${selected}`)
  if (input) input.checked = true
})()
</script>

## Creating the project

Once the tools are installed, close your system terminal and launch Visual Studio Code from the start menu (Continue without Signing In). If you already had VS Code running, you may need to restart it to pick up the newly installed tools.

Select **Open Folder**, and create and open a new folder named `poll-box` in a location where you would like to keep your projects (e.g. Documents or Dev). After opening poll-box, choose to **Trust this folder**.

Select **Terminal → New Terminal** from the menu bar (click three dots if the menu isn't visible). This opens a terminal within the editor, already positioned in our project folder.

> If you are low on screen space, close ✕ the Chat panel on the right, and the 📄 Explorer panel on the left. You may also scale the interface by Ctrl+Plus/Minus as needed. Make sure the Terminal can fit about 20 lines at least.

### Bringing Vue and FastAPI together

Vue and FastAPI serve quite different purposes. Vue runs in the browser, where it renders our interface and responds to user interactions. FastAPI runs on the server, where we implement operations that clients need to perform and manage data shared between them.

We could set up each independently, but we would then need to configure how the browser reaches our backend during development, how to run the two development servers together, and how to distribute the built frontend with our Python application for production.

[fastapi-vue-setup](https://pypi.org/project/fastapi-vue-setup/) takes care of this dance. It generates a Python project with a FastAPI application, uses Vue's own `create-vue` tool to generate the frontend, and configures the connection between the two. It also provides a development server script and integrates the frontend build into the Python packaging process.

#### Create the project with fastapi-vue-setup

```sh
uvx fastapi-vue-setup .
```

`uvx` runs the setup tool without requiring us to install it permanently. The dot (`.`) refers to the current directory. Alternatively, we could provide a folder name to create a new project directory. Note that the folder name becomes the project name.

Python and Node.js are installed automatically using uv and fnm as needed.

The setup tool launches Vue's interactive project generator. Enable **Vue Router** for navigation and **Pinia** for state management, and otherwise accept the defaults. For this tutorial we will use TypeScript and the Vue example code (do not skip to a blank Vue project). You may customize the choices if you know you want something else.

The example gives us components, assets, a layout and a stylesheet to start with. In the next part, we will turn this interface into our own application.

> This is not a one-time generator. If you ever need to upgrade or change fastapi-vue settings such as default port numbers, just run `uvx fastapi-vue-setup .` again. It can also integrate existing Vue and FastAPI projects that follow the directory structure shown below.

### Exploring the project

Once the setup finishes, the generated files appear in the 📄 Explorer on the left side of VS Code. These are the files and directories we will work with most often:

```text
poll-box/
├── backend/poll_box/
│   ├── app.py             # FastAPI application
│   └── __main__.py        # The poll-box command
├── frontend/
│   ├── src/
│   │   ├── main.ts        # Vue, Vue Router and Pinia initialization
│   │   ├── App.vue        # Root Vue component
│   │   ├── components/    # Other Vue components
│   │   ├── router/        # URL routes and navigation
│   │   └── stores/        # Pinia stores
│   ├── vite.config.ts     # Frontend development and build settings
│   └── package.json       # Frontend dependencies and commands
├── scripts/devserver.py   # Starts both development servers
└── pyproject.toml         # Python project configuration
```

The frontend and backend have their own source files and dependency configurations, but they belong to the same application. Both are ordinary Vue and FastAPI projects, and we will be working with their usual components, stores and endpoints.

Open `backend/poll_box/app.py` and `frontend/src/App.vue` in the editor. If VS Code suggests installing extensions for Python or Vue, accept these to enable language-specific features such as code completion and error highlighting. TypeScript support is already built into VS Code. Close the extension pages it opened, as we don't need them, but make sure you have those two files open.

## Running the application during development

The generated project includes the fastapi-vue development server, which runs both the frontend and backend and automatically reloads them whenever we modify our code files. There is no need to manually restart or rebuild the application.

#### Start the server in the terminal

```sh
uv run scripts/devserver.py
```

On the first run, the development server also installs the frontend dependencies, which will take a moment. Wait until **Vite** says it is ready, and open the localhost:3100 link it shows (Ctrl+Click on Windows and Linux, ⌘+Click on Mac). This opens the application in the integrated browser.

You should see the generated Vue welcome page, with the heading **You did it!**, and below it a **FastAPI: ✅** indicator for successful connection with the backend.

Drag the browser tab to the right edge of the editor area so that we can see our source code and the running application side by side. Keep the terminal visible below them to see messages from the development server.

![Our development environment with Vue source code, integrated browser and running development server](images/01-setup-vscode.webp)

If you are using an external browser, arrange your editor and browser windows side by side instead. This lets us see the effects of our changes without switching between windows. Play around with the app. You can modify `App.vue` or `components/HelloWorld.app` and see how the page changes whenever you save the file.

> Before continuing, make sure the generated page loads and the FastAPI indicator is green. If something is not working, check the development server output in the terminal. If you are in a hurry, you can skip the optional sections below.

## Optional: Check the backend

We can already see the frontend running, but how do we know it is actually communicating with FastAPI?

During development, the backend runs on a separate port (3200) and returns a small JSON object.

#### Open `http://localhost:3200/api/health` in another browser tab

```json
{"status":"ok"}
```

Now try `http://localhost:3100/api/health`. We get the same response, even though port 3100 belongs to our frontend development server.

This is because the setup tool has configured Vite to forward requests under `/api/` to our backend. The frontend can simply use an address such as `/api/health` without having to know where the backend is running. These paths can be modified in `frontend/vite.config.ts`.

The generated Vue component uses this mechanism to check that the backend is reachable, as you can also see in the access log printed in the terminal.

For production, the frontend and API are served together from a single Python application. We will cover this in [Deployment](05-deploy.md).

## Optional: Automated milestone checks

For those who would like to verify their progress automatically, we provide a set of ready-made end-to-end tests. They use Playwright to open our application in a browser and check that it behaves as expected at each milestone. No knowledge of Playwright is required.

If you would like to use them, [download the tutorial test files](https://git.zi.fi/LeoVasanko/fastapi-vue-setup/raw/branch/main/docs/tutorial/poll-box-tests.zip) and extract the archive into the `poll-box/` directory. It adds `playwright.config.ts` and the milestone specifications under `frontend/e2e/`.

Stop the development server to free its ports. The tests start their own server with a fresh temporary database and remove it afterwards.

#### Install the testing suite

```sh
cd frontend
npm install -D @playwright/test
npx playwright install chromium
```

#### Run the complete suite from `frontend/`

```sh
npx playwright test
```

Both Part 1 checks should pass: the example page connects successfully to FastAPI, and the health endpoint returns the expected response. Tests for later stages are skipped automatically until the corresponding features exist, so you can rerun the same command as you progress without choosing individual spec files. The browser check also saves light- and dark-mode screenshots under `frontend/test-results/`.

The tests automatically select an available port and run a production build served by the backend alone. Keep this terminal available for running the checks as you progress. They are entirely optional, and we won't mention testing again.

## Where we are now

We now have a working Vue application connected to a FastAPI backend.

Leave the development server running. In the next part, we will turn the generated Vue example into Poll Box.
