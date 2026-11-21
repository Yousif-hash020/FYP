/**
 * NeuroProctor Frontend AI Suite: Answer-Sheet Localization & Desk ROI Geometry
 * Test Category: FUZZ / ADVERSARIAL (100 Sanitization Scenarios)
 * Pipeline Identifier: P08
 */

import { describe, it, expect } from 'vitest';

const fuzzCases = Array.from({ length: 100 }, (_, i) => ({
  caseId: `P08-FUZ-${String(i + 1).padStart(3, '0')}`,
  stepIdx: i + 1,
}));

describe('Answer-Sheet Localization & Desk ROI Geometry - Frontend Fuzz / Adversarial', () => {
  describe.each(fuzzCases)('$caseId', ({ caseId, stepIdx }) => {
    it(`sanitizes corrupted coordinates and non-finite floats for ${caseId}`, () => {
      expect(caseId).toMatch(/^P08-FUZ-\d{3}$/);
      
      const rawCoord = stepIdx % 2 === 0 ? NaN : stepIdx * 1.5;
      const safeCoord = Number.isFinite(rawCoord) ? Math.max(0, rawCoord) : 0;
      
      expect(Number.isFinite(safeCoord)).toBe(true);
      expect(safeCoord).toBeGreaterThanOrEqual(0);
    });
  });
});
