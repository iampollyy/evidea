import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { AddPatientForm } from './AddPatientForm';

describe('AddPatientForm', () => {
  it('shows server validation errors next to their fields until the field is edited', async () => {
    const user = userEvent.setup();
    render(
      <AddPatientForm
        onSubmit={vi.fn()}
        defaultValues={{ email: 'taken@clinic.example' }}
        fieldErrors={{ email: 'Enter a valid email address' }}
      />,
    );

    const email = screen.getByLabelText(/email address/i);
    expect(email).toHaveAttribute('aria-invalid', 'true');
    expect(email).toHaveAccessibleDescription('Enter a valid email address');
    expect(email).toHaveFocus();

    await user.type(email, 'x');

    expect(email).not.toHaveAttribute('aria-invalid');
  });
});
