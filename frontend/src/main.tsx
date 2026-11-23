import React from 'react';
import ReactDOM from 'react-dom/client';
import { AppShell } from '@yoraito/ui';
import App from './App';
import '@yoraito/ui/styles.css';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);