import { DJANGO_API_URL } from '../api/endpoints';

export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
export const MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB

export function extractImageUrl(row) {
  if (!row || typeof row !== 'object') return null;
  const raw =
    row.imagen_url ||
    row.imagen ||
    row.diseno_imagen_url ||
    row.diseno?.imagen_url ||
    row.diseno?.imagen ||
    null;
  return resolveMediaUrl(raw);
}

export function resolveMediaUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== 'string') return null;
  const trimmed = rawUrl.trim();
  if (!trimmed) return null;
  if (/^(https?:|blob:|data:)/i.test(trimmed)) {
    return trimmed;
  }
  const normalizedPath = trimmed.startsWith('/') ? trimmed : `/${trimmed}`;
  return `${DJANGO_API_URL}${normalizedPath}`;
}

export function validateImageFile(file) {
  if (!file) return null;
  if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) {
    return 'Formato no permitido. Sube una imagen JPG, PNG o WebP.';
  }
  if (file.size > MAX_IMAGE_SIZE_BYTES) {
    return 'La imagen supera el máximo permitido de 5 MB.';
  }
  return null;
}