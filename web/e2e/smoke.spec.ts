/**
 * Lean Playwright smoke (optional). Requires UI on :8080 (docker compose) or :4200.
 *
 *   cd web && npm i -D @playwright/test && npx playwright install chromium
 *   EHR_UI_BASE=http://127.0.0.1:8080 npx playwright test
 */
import { test, expect } from '@playwright/test';

const base = process.env['EHR_UI_BASE'] || 'http://127.0.0.1:8080';

test.describe('Workbench smoke', () => {
  test.beforeEach(async ({ page }) => {
    // Disable auto-start page tours so the backdrop never intercepts nav clicks.
    await page.addInitScript(() => {
      localStorage.setItem(
        'ehr_page_tours_v1',
        JSON.stringify({ completed: {}, disable_auto: true })
      );
    });
  });

  test('home, research wizard, analytics, predict routes render', async ({ page }) => {
    await page.goto(base + '/');
    await expect(page.getByRole('heading', { name: /Researcher workbench/i })).toBeVisible();
    await page.getByRole('link', { name: /Research/i }).first().click();
    await expect(page.getByRole('heading', { name: /Research wizard/i })).toBeVisible();
    await page.goto(base + '/analytics');
    await expect(page.getByRole('heading', { name: /Analytics/i })).toBeVisible();
    await page.goto(base + '/predict');
    await expect(page.getByRole('heading', { name: /Predict/i })).toBeVisible();
    await page.goto(base + '/results');
    await expect(page.getByRole('heading', { name: /Results/i })).toBeVisible();
  });

  test('results figures and analytics quality/curve notes', async ({ page }) => {
    await page.goto(base + '/results');
    await expect(page.getByRole('heading', { name: /Results/i })).toBeVisible();
    // SHAP figure may or may not exist; if listed, img or error alert must be present.
    const figs = page.locator('.figs figure, [data-tour="results-figures"] figure');
    if ((await figs.count()) > 0) {
      const first = figs.first();
      const img = first.locator('img');
      const err = first.locator('.fig-err, [role="alert"]');
      await expect(img.or(err).first()).toBeVisible({ timeout: 10000 });
    }

    await page.goto(base + '/analytics');
    await expect(page.getByRole('heading', { name: /Analytics/i })).toBeVisible();
    const quality = page.locator('[data-tour="analytics-quality"], [data-tour="analytics-curve-hint"], .curve-empty');
    // At least one quality / empty-curve / hint signal for researchers.
    await expect(quality.first()).toBeVisible({ timeout: 15000 });
  });

  test('real-use UI: datasets server path, results drift/registry, predict cohort', async ({
    page,
  }) => {
    await page.goto(base + '/datasets');
    await expect(page.getByRole('heading', { name: /Datasets/i })).toBeVisible();
    await page.getByRole('button', { name: /Server path/i }).click();
    await expect(page.getByText(/Register a CSV already on the API host/i)).toBeVisible();
    await expect(page.getByRole('button', { name: /Register dataset/i })).toBeVisible();

    await page.goto(base + '/results');
    await expect(page.getByRole('heading', { name: /Results/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /Run drift/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /^Registry$/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /Data-ops audit/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Drift \/ PSI/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Model registry/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Data-ops audit/i })).toBeVisible();

    await page.goto(base + '/predict');
    await expect(page.getByRole('heading', { name: /Predict/i })).toBeVisible();
    // Cohort controls render when a model schema is available; otherwise CTA to train.
    const cohort = page.getByRole('heading', { name: /Cohort \/ batch scoring/i });
    const trainCta = page.getByRole('link', { name: /Train a model first/i });
    await expect(cohort.or(trainCta).first()).toBeVisible({ timeout: 15000 });
    if (await cohort.isVisible()) {
      await expect(page.getByRole('button', { name: /Score feature CSV/i })).toBeVisible();
      await expect(page.getByRole('button', { name: /Events → features → score/i })).toBeVisible();
    }
  });
});
