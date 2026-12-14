/**
 * FastAPI-Vue Vite Plugin
 * auto-upgrade@fastapi-vue-setup -- remove this if you edit the plugin
 *
 * Configures Vite for FastAPI backend integration:
 * - Proxies /api/* requests to the FastAPI backend
 * - Builds to the Python module's frontend-build directory
 * - Embeds an app-specific base path that Frontend replaces at runtime
 * - Disables Vite's screen clearing on startup
 *
 * Options:
 *   paths - Array of paths to proxy (default: ['/api'])
 */

function getPublicPath(publicUrl) {
  const isUrl = /^https?:\/\//i.test(publicUrl)
  if ((!isUrl && !publicUrl.startsWith('/')) || publicUrl.startsWith('//')) {
    throw new Error('PUBLIC_URL must be an HTTP(S) URL or an absolute path')
  }
  const parsed = new URL(publicUrl, 'http://localhost')
  if (parsed.search || parsed.hash) {
    throw new Error('PUBLIC_URL must not contain a query string or fragment')
  }
  return parsed.pathname
}

export default function fastapiVue({ paths = ['/api'] } = {}) {
  const backendUrl = process.env.ENVPREFIX_BACKEND_URL || 'http://localhost:TEMPLATE_DEV_PORT'

  return {
    name: 'vite-plugin-fastapi-MODULE_NAME',
    config: (_, { command }) => {
      const building = command === 'build'
      const publicPath = building
        ? '/__ENVPREFIX_PUBLIC_URL__/'
        : getPublicPath(process.env.ENVPREFIX_PUBLIC_URL || '/')
      const prefix = building ? '' : publicPath.replace(/\/+$/, '')

      // Build proxy configuration for each path
      const proxy = {}
      for (const path of paths) {
        const proxyPath = `${prefix}${path}`
        proxy[proxyPath] = {
          target: backendUrl,
          changeOrigin: false,
          ws: true,
        }
        if (prefix) {
          proxy[proxyPath].rewrite = requestPath => requestPath.slice(prefix.length) || '/'
        }
      }

      return {
        base: publicPath,
        clearScreen: false,
        server: { proxy },
        build: {
          outDir: '../MODULE_DIR/frontend-build',
          emptyOutDir: true,
        },
      }
    },
  }
}
