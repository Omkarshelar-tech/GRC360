import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';
import '@testing-library/jest-dom';
import App from './App';

test('renders GRC360 login page title', async () => {
  render(<App />);
  const headingElement = await screen.findByText(/Sign In to GRC360/i);
  expect(headingElement).toBeInTheDocument();
});
