# frontend

This template should help get you started developing with Vue 3 in Vite.

## Recommended IDE Setup

[VS Code](https://code.visualstudio.com/) + [Vue (Official)](https://marketplace.visualstudio.com/items?itemName=Vue.volar) (and disable Vetur).

## Recommended Browser Setup

- Chromium-based browsers (Chrome, Edge, Brave, etc.):
  - [Vue.js devtools](https://chromewebstore.google.com/detail/vuejs-devtools/nhdogjmejiglipccpnnnanhbledajbpd)
  - [Turn on Custom Object Formatter in Chrome DevTools](http://bit.ly/object-formatters)
- Firefox:
  - [Vue.js devtools](https://addons.mozilla.org/en-US/firefox/addon/vue-js-devtools/)
  - [Turn on Custom Object Formatter in Firefox DevTools](https://fxdx.dev/firefox-devtools-custom-object-formatters/)

## Customize configuration

See [Vite Configuration Reference](https://vite.dev/config/).

## Project Setup

```sh
npm install
```

### Compile and Hot-Reload for Development

Run the integrated Vite and FastAPI servers from the project root:

```sh
cd ..
uv run scripts/devserver.py
```

### Compile and Minify for Production

Build the frontend and Python packages from the project root:

```sh
cd ..
uv build
```

### Run End-to-End Tests with [Playwright](https://playwright.dev)

Start the development or production application first. Then, from this directory:

```sh
# Install Chromium for the first run
npx playwright install chromium

# Test the application at http://localhost:3100
npm run test:e2e

# Override the URL when using different ports
PLAYWRIGHT_BASE_URL=http://localhost:4100 npm run test:e2e

# Save the screenshot in a chosen directory
SCREENSHOT_DIR=test-results/screenshots npm run test:e2e

# Run only the poll frontend tests
npm run test:e2e -- e2e/polls.spec.js

# Run the tests in debug mode
npm run test:e2e -- --debug
```
