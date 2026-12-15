import { useState } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../features/auth/context/AuthContext';
import { ToastProvider } from '../shared/ui/ToastContext';
import { ErrorBoundary } from './ErrorBoundary';
import { createAppQueryClient } from './queryClient';

export function AppProviders({ children }) {
  const [queryClient] = useState(() => createAppQueryClient());

  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider>{children}</AuthProvider>
        </ToastProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}