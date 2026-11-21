import { chromium } from '@playwright/test';
import fs from 'fs';
import path from 'path';

async function measureFrontendPaint() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext();
  const page = await context.newPage();

  // Create an authentic DOM harness matching LiveMonitoring / Candidate cards
  const htmlContent = `
    <!DOCTYPE html>
    <html>
      <head>
        <style>
          body { margin: 0; background: #0b0f19; font-family: sans-serif; color: white; }
          .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; padding: 20px; }
          .card { background: #1a2234; border: 1px solid #2d3748; border-radius: 8px; padding: 12px; position: relative; }
          .canvas-box { position: relative; width: 320px; height: 240px; background: #000; border-radius: 4px; overflow: hidden; }
          .bbox { position: absolute; border: 2px solid #10b981; }
          .badge { position: absolute; top: 4px; left: 4px; background: rgba(0,0,0,0.7); font-size: 11px; padding: 2px 6px; }
        </style>
      </head>
      <body>
        <div id="root">
          <div class="grid" id="candidates-container"></div>
          <div id="alerts-log"></div>
        </div>
        <script>
          window.applyTelemetryUpdate = function(tracePayload) {
            const tStart = performance.now();
            const data = typeof tracePayload === 'string' ? JSON.parse(tracePayload) : tracePayload;
            
            const container = document.getElementById('candidates-container');
            container.innerHTML = '';
            
            // Render 3 candidates with bounding boxes, HUD badges, and telemetry
            (data.candidate_telemetry || []).forEach(cand => {
              const card = document.createElement('div');
              card.className = 'card';
              
              const canvasBox = document.createElement('div');
              canvasBox.className = 'canvas-box';
              
              if (cand.face_bbox) {
                const bbox = document.createElement('div');
                bbox.className = 'bbox';
                const [x1, y1, x2, y2] = cand.face_bbox;
                bbox.style.left = (x1 * 0.5) + 'px';
                bbox.style.top = (y1 * 0.5) + 'px';
                bbox.style.width = ((x2 - x1) * 0.5) + 'px';
                bbox.style.height = ((y2 - y1) * 0.5) + 'px';
                bbox.style.borderColor = cand.verification_status === 'MATCH' ? '#10b981' : '#ef4444';
                canvasBox.appendChild(bbox);
              }
              
              const badge = document.createElement('div');
              badge.className = 'badge';
              badge.textContent = cand.candidate_id + ' | Suspicion: ' + cand.suspicion_score.toFixed(1);
              canvasBox.appendChild(badge);
              
              card.appendChild(canvasBox);
              container.appendChild(card);
            });
            
            const stateUpdateDuration = performance.now() - tStart;
            
            return new Promise((resolve) => {
              requestAnimationFrame(() => {
                // Measure layout and paint completion
                const paintCompletion = performance.now() - tStart;
                const layoutPaintDuration = paintCompletion - stateUpdateDuration;
                resolve({
                  frontend_state_update_ms: Math.round(stateUpdateDuration * 100) / 100,
                  browser_layout_paint_ms: Math.round(layoutPaintDuration * 100) / 100,
                  total_frontend_ms: Math.round(paintCompletion * 100) / 100
                });
              });
            });
          };
        </script>
      </body>
    </html>
  `;

  await page.setContent(htmlContent);

  // Read trace payloads from temporary input or arguments
  const inputArg = process.argv[2];
  let tracePayloads = [];
  if (inputArg && fs.existsSync(inputArg)) {
    tracePayloads = JSON.parse(fs.readFileSync(inputArg, 'utf-8'));
  } else {
    // Default 3-candidate payload for standalone test
    tracePayloads = Array.from({ length: 20 }, (_, i) => ({
      trace_id: `trace_${i}`,
      candidate_telemetry: [
        { candidate_id: 'student_001', face_bbox: [50, 100, 150, 220], verification_status: 'MATCH', suspicion_score: 5.0 },
        { candidate_id: 'student_002', face_bbox: [250, 100, 350, 220], verification_status: 'MATCH', suspicion_score: 8.0 },
        { candidate_id: 'student_003', face_bbox: [450, 100, 550, 220], verification_status: 'MATCH', suspicion_score: 12.0 }
      ]
    }));
  }

  const results = [];
  for (const payload of tracePayloads) {
    const timing = await page.evaluate((p) => window.applyTelemetryUpdate(p), payload);
    results.push(timing);
  }

  await browser.close();

  const outputFile = process.argv[3];
  if (outputFile) {
    fs.writeFileSync(outputFile, JSON.stringify(results, null, 2), 'utf-8');
  } else {
    console.log(JSON.stringify(results, null, 2));
  }
}

measureFrontendPaint().catch(err => {
  console.error(err);
  process.exit(1);
});
