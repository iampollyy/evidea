import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import {
  belowThresholdHypothesesMock,
  clinicalFactorsMock,
  explanationStatesMock,
  hypothesesMock,
  labFactorsMock,
} from '@/shared/mocks/predictions.mock';
import type { ExplanationState } from '@/shared/types/predictions.types';
import { PredictionReport, type PredictionReportProps } from './PredictionReport';

const [top] = hypothesesMock;

function renderReport(props: Partial<PredictionReportProps> = {}) {
  render(
    <PredictionReport
      hypotheses={hypothesesMock}
      explanations={explanationStatesMock}
      clinicalFactors={clinicalFactorsMock}
      labFactors={labFactorsMock}
      {...props}
    />,
  );
  return userEvent.setup();
}

describe('PredictionReport', () => {
  it('labels the evidence with the real model names outside demo mode', () => {
    renderReport();

    expect(screen.queryByRole('note', { name: 'Demo mode' })).not.toBeInTheDocument();
    expect(screen.getByText('Transformer')).toBeInTheDocument();
    expect(screen.getByText('Gradient Boosting')).toBeInTheDocument();
  });

  it('marks demo results and does not attribute them to the trained models', () => {
    renderReport({ isDemo: true });

    expect(screen.getByRole('note', { name: 'Demo mode' })).toHaveTextContent(
      'no trained model is connected',
    );
    expect(screen.queryByText('Transformer')).not.toBeInTheDocument();
    expect(screen.queryByText('Gradient Boosting')).not.toBeInTheDocument();
    expect(screen.getAllByText('Demo model')).toHaveLength(2);
    expect(screen.getByText('Demo model score')).toBeInTheDocument();
  });

  it('flags hypotheses against the alert threshold when one is reached', () => {
    renderReport();

    expect(screen.queryByText(/no disease reached the alert threshold/i)).not.toBeInTheDocument();
    expect(screen.getByText('Above alert threshold (45%)')).toBeInTheDocument();
    expect(screen.getByText('Below alert threshold (70%)')).toBeInTheDocument();
    expect(screen.getByText('Ensemble model score')).toBeInTheDocument();
  });

  it('says so when no hypothesis reached its alert threshold', () => {
    renderReport({ hypotheses: belowThresholdHypothesesMock });

    expect(screen.getByRole('status')).toHaveTextContent('No disease reached the alert threshold.');
    expect(screen.queryByText(/^Above alert threshold/)).not.toBeInTheDocument();
    expect(screen.getByText('Below the alert threshold')).toBeInTheDocument();
  });

  it('shows no threshold state for models without thresholds', () => {
    renderReport({
      hypotheses: hypothesesMock.map((h) => ({
        ...h,
        alertThreshold: null,
        aboveThreshold: null,
        weakSignal: false,
      })),
    });

    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    expect(screen.queryByText(/alert threshold/i)).not.toBeInTheDocument();
  });

  it('lists weak-signal diseases in their own group with their rank', () => {
    renderReport();

    const weak = screen.getByRole('region', { name: 'Weak signal' });
    expect(within(weak).getByText('Pompe Disease')).toBeInTheDocument();
    expect(within(weak).getByText('3')).toBeInTheDocument();
    expect(within(weak).queryByText('Duchenne Muscular Dystrophy')).not.toBeInTheDocument();
    const list = screen.getByRole('region', { name: 'Ranked Diagnostic Hypotheses' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(4);
    expect(within(weak).getAllByRole('listitem')).toHaveLength(1);
  });

  it('explains that LIME was not computed instead of showing an empty chart', async () => {
    const explanations: Record<string, ExplanationState> = {
      [top.id]: {
        status: 'ready',
        explanation: { shap: [], lime: null },
      },
    };
    const user = renderReport({ explanations, isDemo: true });

    await user.click(screen.getByRole('button', { name: /view full explanation/i }));
    expect(
      screen.getByText('The model returned no feature contributions for this method.'),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'LIME' }));
    expect(
      screen.getByText('LIME weights were not computed for this prediction run.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('shows a load failure with a retry instead of the contributions chart', async () => {
    const onExplanationRetry = vi.fn();
    const user = renderReport({
      explanations: {
        [top.id]: { status: 'error', message: 'Unable to load explanations: HTTP 503' },
      },
      clinicalFactors: [],
      labFactors: [],
      factorsError: 'The explanation for this hypothesis could not be loaded.',
      onExplanationRetry,
    });

    const evidence = screen.getByRole('complementary', { name: 'Multimodal Evidence Fusion' });
    expect(within(evidence).getAllByRole('alert')).toHaveLength(2);
    expect(within(evidence).queryByText('No contributing factors')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /view full explanation/i }));
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('could not be loaded');
    expect(alert).toHaveTextContent('HTTP 503');
    expect(screen.queryByRole('radiogroup')).not.toBeInTheDocument();

    await user.click(within(alert).getByRole('button', { name: 'Try again' }));
    expect(onExplanationRetry).toHaveBeenCalledWith(top.id);
  });
});
