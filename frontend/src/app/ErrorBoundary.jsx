import { Component } from 'react';
import { ErrorState } from '../shared/ui/ErrorState';

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      message: error?.message || 'Ocurrió un error al renderizar esta vista.',
    };
  }

  handleReset = () => {
    this.setState({ hasError: false, message: '' });
  };

  render() {
    if (this.state.hasError) {
      return (
        <ErrorState
          title="Ocurrió un fallo inesperado en la interfaz"
          message={this.state.message}
          onRetry={this.handleReset}
        />
      );
    }
    return this.props.children;
  }
}