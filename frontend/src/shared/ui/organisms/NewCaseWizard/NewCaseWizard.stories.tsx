import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { labResultsMock } from '@/shared/mocks/labResults.mock';
import { patientBannerMock, vitalSignsMock } from '@/shared/mocks/patientProfile.mock';
import { NewCaseWizard } from './NewCaseWizard';

const meta = {
  title: 'Organisms/NewCaseWizard',
  component: NewCaseWizard,
  args: {
    patient: patientBannerMock,
    step: 'vitals',
    vitals: null,
    anamnesis: null,
    anamnesisErrors: {},
    vitalsErrors: {},
    labResults: labResultsMock,
    labError: null,
    isSubmitting: false,
    submitError: null,
    onVitalsSave: fn(),
    onAnamnesisSave: fn(),
    onBack: fn(),
    onCancel: fn(),
    onSubmit: fn(),
  },
  parameters: {
    layout: 'padded',
  },
  tags: ['autodocs'],
} satisfies Meta<typeof NewCaseWizard>;

export default meta;
type Story = StoryObj<typeof meta>;

export const VitalSigns: Story = {};

export const Anamnesis: Story = {
  args: { step: 'anamnesis', vitals: vitalSignsMock },
};

export const AnamnesisError: Story = {
  args: {
    step: 'anamnesis',
    anamnesisErrors: { chiefComplaint: 'Chief complaint must be at least 10 characters.' },
  },
};

export const LaboratoryData: Story = {
  args: { step: 'laboratory' },
};

export const Submitting: Story = {
  args: { step: 'laboratory', isSubmitting: true },
};

export const SubmitError: Story = {
  args: { step: 'laboratory', submitError: 'Unable to create clinical case: HTTP 500' },
};
