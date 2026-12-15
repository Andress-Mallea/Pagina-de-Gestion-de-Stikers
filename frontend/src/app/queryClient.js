import { QueryClient } from '@tanstack/react-query';

export function createAppQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Evita refetch redundante durante 30s manteniendo datos frescos entre vistas
        staleTime: 30_000,
        // Libera entradas inactivas tras 3 minutos para evitar acumulación de RAM en jornadas largas
        gcTime: 180_000,
        refetchOnWindowFocus: false,
        retry: (failureCount, error) => {
          const status = error?.status;
          // Jamás reintentar errores de validación, auth o negocio (4xx)
          if (status && status >= 400 && status < 500) {
            return false;
          }
          return failureCount < 2;
        },
      },
      mutations: {
        retry: false,
      },
    },
  });
}