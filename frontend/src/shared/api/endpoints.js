import { createApiClient } from './client';

export const DJANGO_API_URL = (import.meta.env.VITE_DJANGO_API_URL || '').replace(/\/$/, '');
export const FLASK_API_URL = (import.meta.env.VITE_FLASK_API_URL || '').replace(/\/$/, '');

export const djangoApi = createApiClient(DJANGO_API_URL);
export const flaskApi = createApiClient(FLASK_API_URL);