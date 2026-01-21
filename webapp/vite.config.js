import { defineConfig } from 'vite'
import { resolve } from 'path'

export default defineConfig({
    root: 'public',
    publicDir: '../static',
    build: {
        outDir: '../dist',
        assetsDir: 'assets',
        emptyOutDir: true,
        rollupOptions: {
            input: {
                main: resolve(__dirname, 'public/index.html')
            }
        }
    },
    server: {
        port: 5173,
        host: true
    },
    resolve: {
        alias: {
            '/src': resolve(__dirname, 'src')
        }
    }
})
