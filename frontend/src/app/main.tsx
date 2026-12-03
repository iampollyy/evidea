import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { Provider } from 'react-redux';
import '../styles/reset.css';
import '../styles/index.scss';
import { sessionExpired } from '@/store/sessionSlice';
import { store } from '@/store/store';
import { setUnauthorizedHandler } from '@/utils/http';
import { App } from './App.tsx';

setUnauthorizedHandler(() => store.dispatch(sessionExpired()));

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Provider store={store}>
      <App />
    </Provider>
  </StrictMode>,
);
