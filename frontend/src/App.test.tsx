import { cleanup, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';

function response(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

beforeEach(() => {
  sessionStorage.clear();
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('Hermes Capital dashboard', () => {
  it('starts in a clearly labelled synthetic demo', () => {
    render(<App />);

    expect(screen.getByText('Données de démonstration synthétiques')).toBeInTheDocument();
    expect(screen.getByText('Fonds Horizon')).toBeInTheDocument();
    expect(screen.getByText('Valorisation synthétique')).toBeInTheDocument();
    expect(screen.getByText('Valeurs fictives pour aperçu UI — ne représentent aucun portefeuille réel.')).toBeInTheDocument();
  });

  it('navigates to portfolio and filters displayed positions', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: 'Portefeuille' }));
    expect(screen.getByRole('heading', { name: 'Portefeuille', level: 1 })).toBeInTheDocument();
    expect(screen.getByText('Air Liquide')).toBeInTheDocument();

    await user.type(screen.getByRole('textbox', { name: 'Rechercher un actif' }), 'apple');
    expect(screen.getByText('Apple Inc.')).toBeInTheDocument();
    expect(screen.queryByText('Air Liquide')).not.toBeInTheDocument();
  });

  it('uses the authenticated API dataset and keeps the bearer session-scoped', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path === '/api/v1/funds') {
        return response({ data: [{ fund_id: 'F-LOCAL-1', fund_name: 'Fonds API', base_currency: 'EUR', mode: 'PAPER', fund_status: 'ACTIVE' }] });
      }
      if (path.endsWith('/portfolio/summary')) {
        return response({ data: { currency: 'EUR', nav: '42.50', settled_cash: '42.50', reserved_cash: '0', available_cash: '42.50', market_value: '0', economic_result: '0', simple_return: '0', quality: 'COMPLETE', accounting_revision: 7 } });
      }
      if (path.endsWith('/portfolio/positions')) return response({ data: [] });
      if (path.includes('/transactions?')) return response({ data: [] });
      if (path.endsWith('/portfolio/allocations')) return response({ data: { lines: [] } });
      if (path.includes('/valuations?')) return response({ data: [] });
      if (path === '/api/v1/system/status') return response({ data: { financial_reads_available: true, market_reads_available: false } });
      throw new Error(`Unexpected request: ${path}`);
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: 'Connecter l’API' }));
    await user.type(screen.getByLabelText('Bearer token'), 'hc_test_token');
    await user.click(screen.getByRole('button', { name: 'Connexion sécurisée' }));

    expect(await screen.findByText('Données de l’API locale')).toBeInTheDocument();
    expect(screen.getByText('Fonds API')).toBeInTheDocument();
    expect(screen.queryByText('Fonds Horizon')).not.toBeInTheDocument();
    expect(screen.getAllByText((content) => content.includes('42,50')).length).toBeGreaterThan(0);
    expect(sessionStorage.getItem('hc.api.token')).toBe('hc_test_token');
    expect(localStorage.length).toBe(0);
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/funds', expect.objectContaining({
      headers: expect.objectContaining({ Authorization: 'Bearer hc_test_token' }),
    }));
  });

  it('does not silently fall back to demo figures after API authentication fails', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response({ detail: 'Principal non autorisé' }, 401)));
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: 'Connecter l’API' }));
    await user.type(screen.getByLabelText('Bearer token'), 'invalid-token');
    await user.click(screen.getByRole('button', { name: 'Connexion sécurisée' }));

    expect(await screen.findByRole('heading', { name: 'Connexion API indisponible' })).toBeInTheDocument();
    expect(screen.queryByText((content) => content.includes('128') && content.includes('450'))).not.toBeInTheDocument();
    expect(screen.getByText('Principal non autorisé')).toBeInTheDocument();
    expect(sessionStorage.getItem('hc.api.token')).toBeNull();
  });
});
