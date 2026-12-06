
// Display a message instead of a thermal image
function showCanvasMessage(title, subtitle, color) {

    ctx.fillStyle = "#080808";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.textAlign = "center";

    ctx.fillStyle = color;
    ctx.font = "24px Arial";

    ctx.fillText(
        title,
        canvas.width / 2,
        canvas.height / 2 - 15
    );

    ctx.fillStyle = "#999999";
    ctx.font = "16px Arial";

    ctx.fillText(
        subtitle,
        canvas.width / 2,
        canvas.height / 2 + 20
    );

    ctx.textAlign = "left";
}


// Update connection status
function updateConnectionStatus(mode) {

    const status =
        document.getElementById("connection-status");

    if (mode === "real") {

        status.textContent = "ESP32 Connected";
        status.style.backgroundColor = "#2e7d32";

    } else {

        status.textContent = "Simulation Mode";
        status.style.backgroundColor = "#1565c0";
    }
}


// Update GPS and drone telemetry
function updateTelemetry(gps, maxTemp) {

    const position =
        document.getElementById("telemetry-xyz");

    const battery =
        document.getElementById("telemetry-batt");

    document.getElementById(
        "telemetry-temp"
    ).textContent = maxTemp;

    document.getElementById(
        "telemetry-alt"
    ).textContent = "Unavailable";


    // Display GPS coordinates
    if (
        gps &&
        gps.gps_valid &&
        Number.isFinite(gps.latitude) &&
        Number.isFinite(gps.longitude)
    ) {

        const latitude = gps.latitude.toFixed(7);
        const longitude = gps.longitude.toFixed(7);

        const label = gps.simulated
            ? "Simulated GPS"
            : "GPS Valid";

        position.innerHTML = `
            <br>${label}<br>
            Latitude: ${latitude}°<br>
            Longitude: ${longitude}°
        `;

        position.style.color = "#4caf50";

    } else {

        position.textContent = "GPS Unavailable";
        position.style.color = "#ff9800";
    }


    // Display battery percentage
    if (
        gps &&
        Number.isFinite(gps.battery) &&
        gps.battery >= 0 &&
        gps.battery <= 100
    ) {

        battery.textContent =
            `${gps.battery}%` +
            (gps.simulated ? " (Simulated)" : "");

        if (gps.battery < 20) {

            battery.style.color = "#ef5350";

        } else if (gps.battery < 50) {

            battery.style.color = "#ff9800";

        } else {

            battery.style.color = "#4caf50";
        }

    } else {

        battery.textContent = "Unavailable";
        battery.style.color = "#999999";
    }
}


// Update anomaly information
function updateAnomalyList(data) {

    const detection = data.detection;
    const gps = data.gps;

    const list =
        document.getElementById("anomalies-list");

    list.replaceChildren();
    list.style.listStyle = "none";
    list.style.paddingLeft = "0";


    // Detection summary
    const summary = document.createElement("li");

    summary.style.color = "#e0e0e0";
    summary.style.marginBottom = "15px";
    summary.style.lineHeight = "1.8";

    summary.innerHTML = `
        <strong>Detected regions:</strong>
        ${detection.anomalies.length}<br>

        <strong>Background temperature:</strong>
        ${detection.background_temp.toFixed(1)} °C<br>

        <strong>Frame ID:</strong>
        ${data.frame_id}<br>

        <strong>Detection time:</strong>
        ${data.processing_time_ms.toFixed(3)} ms
    `;

    list.appendChild(summary);


    // Normal frame
    if (!detection.anomaly) {

        const item = document.createElement("li");

        item.style.color = "#4caf50";
        item.style.lineHeight = "1.8";

        item.innerHTML = `
            <strong>No anomalies detected</strong><br>
            Normal frame skipped.<br>
            Monitoring thermal data...
        `;

        list.appendChild(item);

        return;
    }


    // Display each anomaly
    detection.anomalies.forEach((region, index) => {

        const [x1, y1, x2, y2] = region.bbox;

        const width = x2 - x1;
        const height = y2 - y1;

        const centerX = (x1 + x2) / 2;
        const centerY = (y1 + y2) / 2;

        const areaPercentage =
            (region.area / 768) * 100;

        const detectedTime =
            new Date(data.timestamp * 1000)
                .toLocaleString();


        // GPS information for this detection
        let gpsInfo = "Drone GPS: Unavailable";

        if (
            gps &&
            gps.gps_valid &&
            Number.isFinite(gps.latitude) &&
            Number.isFinite(gps.longitude)
        ) {

            gpsInfo = `
                Drone latitude:
                ${gps.latitude.toFixed(7)}°<br>

                Drone longitude:
                ${gps.longitude.toFixed(7)}°<br>

                GPS source:
                ${gps.simulated ? "Simulation" : "ESP32"}
            `;
        }


        const item = document.createElement("li");

        item.style.borderTop = "1px solid #444";
        item.style.paddingTop = "12px";
        item.style.marginBottom = "15px";
        item.style.lineHeight = "1.8";

        item.innerHTML = `
            <strong>#${index + 1} — High Heat</strong><br>

            Max temperature:
            ${region.max_temp.toFixed(1)} °C<br>

            Average temperature:
            ${region.avg_temp.toFixed(1)} °C<br>

            Local background temperature:
            ${region.local_background_temp.toFixed(1)} °C<br>

            Max local temperature difference:
            ${region.max_local_difference.toFixed(1)} °C<br>

            Average local temperature difference:
            ${region.avg_local_difference.toFixed(1)} °C<br>

            Pixel position (X, Y):
            (${centerX.toFixed(1)},
            ${centerY.toFixed(1)})<br>

            Bounding Box:
            [${region.bbox.join(", ")}]<br>

            Region size:
            ${width} × ${height}<br>

            Affected pixels:
            ${region.area} / 768<br>

            Affected area:
            ${areaPercentage.toFixed(2)}%<br>

            <br>

            <strong>Detection Location</strong><br>

            Detected time:
            ${detectedTime}<br>

            ${gpsInfo}
        `;

        list.appendChild(item);
    });
}


// Draw abnormal thermal frames
function drawAnomalyFrame(frame, detection) {

    // Use original UI rendering function
    renderThermalGrid(frame);

    const cellWidth = canvas.width / 32;
    const cellHeight = canvas.height / 24;

    detection.anomalies.forEach((region, index) => {

        const [x1, y1, x2, y2] = region.bbox;

        ctx.strokeStyle = "#00ff00";
        ctx.lineWidth = 2;

        ctx.strokeRect(
            x1 * cellWidth,
            y1 * cellHeight,
            (x2 - x1) * cellWidth,
            (y2 - y1) * cellHeight
        );

        ctx.fillStyle = "#00ff00";
        ctx.font = "16px Arial";

        const label =
            `#${index + 1}: ${region.max_temp.toFixed(1)} C`;

        ctx.fillText(
            label,
            Math.min(
                x1 * cellWidth,
                canvas.width - 150
            ),
            Math.max(
                y1 * cellHeight - 8,
                18
            )
        );
    });
}


// Receive thermal and GPS data
async function updateThermalFrame() {

    let gps = null;

    try {

        const response = await fetch("/api/frame", {
            cache: "no-store"
        });

        const data = await response.json();

        gps = data.gps;

        if (!response.ok) {

            throw new Error(
                data.error || "Thermal request failed"
            );
        }

        const frame = data.thermal_data;
        const detection = data.detection;

        updateConnectionStatus(data.mode);

        updateAnomalyList(data);


        // Display abnormal frames only
        if (
            data.display_frame === true &&
            detection.anomaly &&
            frame !== null
        ) {

            drawAnomalyFrame(frame, detection);

            const maxTemp = Math.max(...frame.flat());

            updateTelemetry(
                gps,
                `${maxTemp.toFixed(1)} °C`
            );

        } else {

            // Skip normal thermal frames
            showCanvasMessage(
                "No Anomalies Detected",
                "Monitoring... Normal frames skipped.",
                "#4caf50"
            );

            // GPS continues to update
            updateTelemetry(
                gps,
                "Normal frame skipped"
            );
        }

    } catch (error) {

        console.error(error);

        const status =
            document.getElementById("connection-status");

        status.textContent = "Thermal Disconnected";
        status.style.backgroundColor = "#c62828";

        showCanvasMessage(
            "Connection Lost",
            "Waiting for thermal data...",
            "#ef5350"
        );

        const list =
            document.getElementById("anomalies-list");

        list.replaceChildren();

        const item = document.createElement("li");

        item.style.color = "#ef5350";
        item.textContent = "No thermal data received";

        list.appendChild(item);

        // GPS may still be available
        updateTelemetry(gps, "Unavailable");

    } finally {

        setTimeout(updateThermalFrame, 100);
    }
}


// Update telemetry heading without changing original HTML
const telemetryCard = document.getElementById(
    "telemetry-xyz"
).closest(".card");

if (telemetryCard) {

    telemetryCard.querySelector("h2").textContent =
        "Drone Telemetry";
}


// Clear original sample frame
showCanvasMessage(
    "ThermoScout",
    "Waiting for thermal and GPS data...",
    "#00bcd4"
);

document.getElementById(
    "connection-status"
).textContent = "Connecting...";

document.getElementById(
    "anomalies-list"
).replaceChildren();

updateTelemetry(null, "Unavailable");


// Start monitoring
updateThermalFrame();
