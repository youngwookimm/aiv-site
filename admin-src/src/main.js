import { mount } from 'svelte'
import './app.css'
import App from './App.svelte'

mount(App, { target: document.getElementById('app') })

if (import.meta.env.MODE === 'development') import('./lib/debug.js')
