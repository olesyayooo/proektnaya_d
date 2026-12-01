import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import { ScreenBoundary } from './app/ScreenBoundary';
import './style.css';

createRoot(document.getElementById('root')).render(<StrictMode><ScreenBoundary><App/></ScreenBoundary></StrictMode>);
