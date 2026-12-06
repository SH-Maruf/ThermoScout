const canvas = document.getElementById('thermalCanvas');
const ctx = canvas.getContext('2d');

// MLX96040 Sensor Dimensions
const GRID_COLS = 32;
const GRID_ROWS = 24;

// Sample 32x24 frame
function generateSampleThermalFrame() {
  const frame = [];
  for (let r = 0; r < GRID_ROWS; r++) {
    const row = [];
    for (let c = 0; c < GRID_COLS; c++) {
      // Distance from a target center anomaly near row 10, col 15
      const dist = Math.hypot(r - 10, c - 15);
      if (dist < 4) {
        row.push(Math.floor(220 - dist * 35)); // Heat peak ~220°C
      } else if (dist < 8) {
        row.push(Math.floor(80 - dist * 5));
      } else {
        row.push(25 + Math.floor(Math.random() * 3)); // Ambient ~25°C
      }
    }
    frame.push(row);
  }
  return frame;
}

// Temperature values to color 
function getThermalColor(temp) {
  
  const norm = Math.min(Math.max((temp - 20) / 180, 0), 1);

  if (norm < 0.25) {
    
    const b = Math.floor(255 * (norm / 0.25));
    return `rgb(0, 0, ${b})`;
  } else if (norm < 0.5) {
   
    const r = Math.floor(255 * ((norm - 0.25) / 0.25));
    return `rgb(${r}, 0, 150)`;
  } else if (norm < 0.75) {
    
    const g = Math.floor(255 * ((norm - 0.5) / 0.25));
    return `rgb(255, ${g}, 0)`;
  } else {
    
    const g = Math.floor(255 * ((norm - 0.75) / 0.25));
    return `rgb(255, 255, ${g})`;
  }
}

// Rendering 32x24 thermal pixel grid
function renderThermalGrid(gridData) {
  const cellWidth = canvas.width / GRID_COLS;
  const cellHeight = canvas.height / GRID_ROWS;

  for (let r = 0; r < GRID_ROWS; r++) {
    for (let c = 0; c < GRID_COLS; c++) {
      const temp = gridData[r][c];
      ctx.fillStyle = getThermalColor(temp);
      ctx.fillRect(c * cellWidth, r * cellHeight, cellWidth, cellHeight);
    }
  }

  drawHUDOverlay();
}

// Crosshair
function drawHUDOverlay() {
  const width = canvas.width;
  const height = canvas.height;
  const centerX = width / 2;
  const centerY = height / 2;

  ctx.strokeStyle = '#00ff00';
  ctx.lineWidth = 2;

  ctx.beginPath();
  ctx.arc(centerX, centerY, 16, 0, Math.PI * 2);
  ctx.moveTo(centerX - 35, centerY);
  ctx.lineTo(centerX + 35, centerY);
  ctx.moveTo(centerX, centerY - 35);
  ctx.lineTo(centerX, centerY + 35);
  ctx.stroke();
}

// Initial Render Cycle
const currentFrame = generateSampleThermalFrame();
renderThermalGrid(currentFrame);