let allFlights = [];
let selectedFile = null;

/* =========================================================
   NAVIGATION
   ========================================================= */

function showDashboard() {
    document.getElementById("dashboardSection").classList.remove("hidden");
    document.getElementById("singleSection").classList.add("hidden");
}

function showSingleFlight() {
    document.getElementById("dashboardSection").classList.add("hidden");
    document.getElementById("singleSection").classList.remove("hidden");
}

function openUpload() {
    document.getElementById("uploadModal").classList.remove("hidden");
}

function closeUpload() {
    document.getElementById("uploadModal").classList.add("hidden");
}

function closeDetail() {
    document.getElementById("detailModal").classList.add("hidden");
}

/* =========================================================
   FILE SELECT
   ========================================================= */

function fileSelected() {
    const input = document.getElementById("csvFile");

    if (!input.files.length) {
        return;
    }

    selectedFile = input.files[0];

    const selected = document.getElementById("selectedFile");

    selected.textContent = "Selected: " + selectedFile.name;
    selected.classList.remove("hidden");
}

/* =========================================================
   CSV UPLOAD
   ========================================================= */

async function uploadCSV() {
    const errorBox = document.getElementById("uploadError");
    errorBox.classList.add("hidden");

    if (!selectedFile) {
        errorBox.textContent = "Please select a CSV file.";
        errorBox.classList.remove("hidden");
        return;
    }

    const button = document.getElementById("uploadButton");

    button.disabled = true;
    button.textContent = "Analyzing flights...";

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
        const response = await fetch("/api/predict-batch", {
            method: "POST",
            body: formData
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.message || "Upload failed");
        }

        /*
         * IMPORTANT:
         * Keep the complete backend response.
         * We do not throw away model fields here.
         */
        allFlights = Array.isArray(result.flights) ? result.flights : [];

        closeUpload();
        showDashboard();

        updateSummary(result);
        renderFlights(allFlights);

    } catch (error) {
        console.error(error);
        errorBox.textContent = error.message || "Upload failed";
        errorBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "Analyze Flights";
    }
}

/* =========================================================
   UPDATE SUMMARY
   ========================================================= */

function updateSummary(result) {
    document.getElementById("totalFlights").textContent =
        safeDisplay(result.total_flights, 0);

    document.getElementById("delayedFlights").textContent =
        safeDisplay(result.delayed, 0);

    document.getElementById("riskFlights").textContent =
        Number(result.high_risk || 0) + Number(result.medium_risk || 0);

    document.getElementById("onTimeFlights").textContent =
        safeDisplay(result.on_time, 0);

    document.getElementById("flightCountText").textContent =
        safeDisplay(result.total_flights, 0) + " flights analyzed by AI";
}

/* =========================================================
   RENDER FLIGHTS
   ========================================================= */

function renderFlights(flights) {
    const container = document.getElementById("flightTable");
    const emptyState = document.getElementById("emptyState");

    if (!Array.isArray(flights) || !flights.length) {
        container.classList.add("hidden");
        emptyState.classList.remove("hidden");
        return;
    }

    emptyState.classList.add("hidden");
    container.classList.remove("hidden");
    container.innerHTML = "";

    flights.forEach((flight, index) => {
        const row = document.createElement("div");
        row.className = "flight-row";
        row.onclick = () => openDetail(flight);

        const riskClass = getRiskClass(flight.risk_level);
        const departure = formatTime(flight.scheduled_departure);

        row.innerHTML = `
            <div class="flight-main">
                <strong>
                    ${escapeHtml(flight.airline ?? "Unknown")}
                    ${escapeHtml(flight.flight_number ?? "")}
                </strong>
                <span>Flight ${index + 1}</span>
            </div>

            <div class="route">
                <span class="airport">
                    ${escapeHtml(flight.origin ?? "-")}
                </span>

                <span class="route-line"></span>

                <span class="airport">
                    ${escapeHtml(flight.destination ?? "-")}
                </span>
            </div>

            <div class="flight-time">
                Departure
                <strong>${escapeHtml(departure)}</strong>
            </div>

            <div>
                <strong class="risk-number ${riskClass}">
                    ${formatProbability(flight.delay_probability)}
                </strong>
            </div>

            <div>
                <span class="status-pill ${riskClass}">
                    ${escapeHtml(flight.risk_level ?? "Unknown")}
                </span>
            </div>
        `;

        container.appendChild(row);
    });
}

/* =========================================================
   SEARCH / FILTER
   ========================================================= */

function filterFlights() {
    const search = document
        .getElementById("searchInput")
        .value
        .toLowerCase();

    const filter = document.getElementById("filterRisk").value;

    const filtered = allFlights.filter(flight => {
        const text = [
            flight.airline,
            flight.flight_number,
            flight.origin,
            flight.destination,
            flight.route,
            flight.prediction_label,
            flight.risk_level
        ]
        .map(value => value ?? "")
        .join(" ")
        .toLowerCase();

        const matchesSearch = text.includes(search);

        let matchesFilter = true;

        if (filter === "Delayed" || filter === "On Time") {
            matchesFilter = flight.prediction_label === filter;
        } else if (
            filter === "High" ||
            filter === "Medium" ||
            filter === "Low"
        ) {
            matchesFilter = flight.risk_level === filter;
        }

        return matchesSearch && matchesFilter;
    });

    renderFlights(filtered);
}

/* =========================================================
   DETAIL MODAL
   ========================================================= */

async function openDetail(flight) {
    const modal = document.getElementById("detailModal");
    const content = document.getElementById("detailContent");

    modal.classList.remove("hidden");

    content.innerHTML = `
        <div class="fg-section">
            <div class="fg-loading">
                <strong>Loading complete AI analysis...</strong><br>
                Fetching Model 1, Model 2 and Explainable AI (SHAP).
            </div>
        </div>
    `;

    try {
        const payload = {
            YEAR: numberOrValue(flight.YEAR ?? flight.year),
            MONTH: numberOrValue(flight.MONTH ?? flight.month),
            DAY: numberOrValue(flight.DAY ?? flight.day),
            DAY_OF_WEEK: numberOrValue(flight.DAY_OF_WEEK ?? flight.day_of_week),
            AIRLINE: String(flight.AIRLINE ?? flight.airline ?? "").trim().toUpperCase(),
            FLIGHT_NUMBER: numberOrValue(flight.FLIGHT_NUMBER ?? flight.flight_number),
            ORIGIN_AIRPORT: String(flight.ORIGIN_AIRPORT ?? flight.origin ?? "").trim().toUpperCase(),
            DESTINATION_AIRPORT: String(flight.DESTINATION_AIRPORT ?? flight.destination ?? "").trim().toUpperCase(),
            SCHEDULED_DEPARTURE: numberOrValue(flight.SCHEDULED_DEPARTURE ?? flight.scheduled_departure),
            SCHEDULED_TIME: numberOrValue(flight.SCHEDULED_TIME ?? flight.scheduled_time),
            DISTANCE: numberOrValue(flight.DISTANCE ?? flight.distance),
            SCHEDULED_ARRIVAL: numberOrValue(flight.SCHEDULED_ARRIVAL ?? flight.scheduled_arrival)
        };

        const response = await fetch("/api/predict", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.message || "Could not load detailed analysis");
        }

        renderDetailedAnalysis(result, flight);

    } catch (error) {
        console.error("Detailed analysis error:", error);
        renderDetailedAnalysis(flight, flight, error.message);
    }
}

function numberOrValue(value) {
    if (value === undefined || value === null || value === "") return value;
    const n = Number(value);
    return Number.isNaN(n) ? value : n;
}

function renderDetailedAnalysis(result, fallbackFlight = {}, errorMessage = "") {
    const content = document.getElementById("detailContent");
    const details = result.flight_details || {};
    const source = { ...fallbackFlight, ...result, ...details };

    const model1 = result.model_1 || {};
    const probability = model1.delay_probability ?? result.delay_probability ?? fallbackFlight.delay_probability;
    const risk = model1.risk_level ?? result.risk_level ?? fallbackFlight.risk_level ?? "Unknown";
    const prediction = model1.prediction_label ?? result.prediction_label ?? fallbackFlight.prediction_label ?? "Unknown";
    const riskClass = getRiskClass(risk);

    content.innerHTML = `
        <div class="fg-results">
            <div class="fg-result-hero">
                <div>
                    <span class="fg-eyebrow">COMPLETE AI FLIGHT ANALYSIS</span>
                    <h2 class="fg-result-title">
                        ${escapeHtml(`${source.airline ?? "Unknown"} ${source.flight_number ?? ""}`.trim())}
                    </h2>
                    <p class="fg-result-subtitle">
                        ${escapeHtml(source.origin ?? "-")}
                        →
                        ${escapeHtml(source.destination ?? "-")}
                        · ${escapeHtml(source.time_of_day ?? "-")}
                    </p>
                    <span class="fg-status ${riskClass}">
                        ${escapeHtml(prediction)} · ${escapeHtml(risk)}
                    </span>
                </div>
                <div class="fg-risk-ring ${riskClass}">
                    <span class="value">${escapeHtml(formatProbability(probability))}</span>
                    <span class="label">ML Delay Probability</span>
                </div>
            </div>

            ${errorMessage ? `<div class="fg-warning">Detailed analysis request failed: ${escapeHtml(errorMessage)}</div>` : ""}
            ${renderKnownFlightDetails({
                ...source,
                prediction_label: prediction,
                risk_level: risk,
                delay_probability: probability
            })}

            ${renderModel1(result)}
            ${renderModel2(result)}
            ${renderExplainableAI(result)}
            ${renderOperationalRecommendations(result)}
        </div>
    `;

    const box = document.querySelector("#detailModal .detail-box");
    if (box) box.scrollTop = 0;
}

function renderModel1(result) {
    const m = result.model_1 || {};

    const prediction =
        m.prediction_label ??
        result.prediction_label;

    const probability =
        m.delay_probability ??
        result.delay_probability;

    const risk =
        m.risk_level ??
        result.risk_level;

    const threshold =
        m.threshold ??
        result.threshold;

    return `
        <div class="fg-section fg-model-section fg-catboost">
            <div class="fg-section-title-row">
                <div><span class="fg-eyebrow">MODEL 1</span><h3>CatBoost ML Prediction</h3></div>
                <span class="fg-badge">MACHINE LEARNING</span>
            </div>
            <div class="fg-grid">
                ${renderMetricCard("Prediction", prediction)}
                ${renderMetricCard("Delay Probability", probability)}
                ${renderMetricCard("ROC-AUC", m.roc_auc)}
                ${renderMetricCard("Decision Threshold", threshold)}
                ${renderMetricCard("Risk Level", risk)}
            </div>
            <div class="fg-explanation-line">
                <strong>Model 1:</strong> CatBoost estimates the probability of a 15+ minute flight delay.
            </div>
        </div>
    `;
}
function renderOperationalRecommendations(result) {

    const data =
        result.operational_recommendations || {};

    const recommendations = Array.isArray(data.recommendations)
        ? data.recommendations
        : [];

    if (!recommendations.length) {
        return `
            <div class="fg-section fg-recommendations">
                <div class="fg-section-title-row">
                    <div>
                        <span class="fg-eyebrow">
                            OPERATIONAL INTELLIGENCE
                        </span>

                        <h3>
                            AI Operational Recommendations
                        </h3>
                    </div>

                    <span class="fg-badge">
                        ACTIONABLE
                    </span>
                </div>

                <p>
                    No specific operational intervention is
                    currently recommended.
                </p>
            </div>
        `;
    }

    return `
        <div class="fg-section fg-recommendations">

            <div class="fg-section-title-row">

                <div>

                    <span class="fg-eyebrow">
                        OPERATIONAL INTELLIGENCE
                    </span>

                    <h3>
                        AI Operational Recommendations
                    </h3>

                </div>

                <span class="fg-badge">
                    ${escapeHtml(
                        data.priority || "NORMAL"
                    )}
                </span>

            </div>


            <div class="fg-recommendation-summary">

                <strong>
                    ${escapeHtml(
                        data.summary || ""
                    )}
                </strong>

            </div>


            ${recommendations.map((item, index) => `
                <div class="recommendation-item">
                    <span class="recommendation-number">${index + 1}.</span>
                    <span class="recommendation-text">${escapeHtml(item)}</span>
                </div>
            `).join("")}

        </div>
    `;
}

function renderModel2(result) {
    const m = result.model_2 || {};
    const r = m.analytical_risk || {};
    const a = m.analytics || {};
    const airline = a.airline || {};
    const origin = a.origin_airport || {};
    const destination = a.destination_airport || {};
    const route = a.route || {};
    const hour = a.departure_hour || {};

    if (!Object.keys(m).length) {
        return `
            <div class="fg-section fg-model-section fg-model2">
                <div class="fg-section-title-row">
                    <div><span class="fg-eyebrow">MODEL 2</span><h3>Historical Analytical Risk Engine</h3></div>
                    <span class="fg-badge">NOT RETURNED</span>
                </div>
                <div class="fg-empty">Model 2 data was not returned by the backend.</div>
            </div>
        `;
    }

    return `
        <div class="fg-section fg-model-section fg-model2">
            <div class="fg-section-title-row">
                <div><span class="fg-eyebrow">MODEL 2</span><h3>Historical Analytical Risk Engine</h3></div>
                <span class="fg-badge">HISTORICAL ANALYTICS</span>
            </div>

            <div class="fg-risk-summary">
                <div class="fg-analytical-score">
                    <span class="key">Historical Risk Score</span>
                    <strong>${escapeHtml(formatNumber(r.score))}</strong>
                    <span class="fg-mini-status ${getRiskClass(r.level)}">${escapeHtml(r.level ?? "Unknown")}</span>
                </div>
                <div class="fg-analytical-message">
                    ${escapeHtml(r.message ?? "Based on historical operational delay rates")}
                </div>
            </div>

            <h4 class="fg-subheading">Historical Operational Analytics</h4>
            <div class="fg-grid">
                ${renderMetricCard("Airline Delay Rate", toPercent(airline.delay_rate))}
                ${renderMetricCard("Airline Flights", airline.flights)}
                ${renderMetricCard("Origin Delay Rate", toPercent(origin.delay_rate))}
                ${renderMetricCard("Origin Flights", origin.flights)}
                ${renderMetricCard("Destination Delay Rate", toPercent(destination.delay_rate))}
                ${renderMetricCard("Destination Flights", destination.flights)}
                ${renderMetricCard("Route Delay Rate", toPercent(route.delay_rate))}
                ${renderMetricCard("Route Flights", route.flights)}
                ${renderMetricCard("Departure-Hour Delay Rate", toPercent(hour.delay_rate))}
                ${renderMetricCard("Departure-Hour Flights", hour.flights)}
                ${renderMetricCard("Airport-Hour Volume", a.airport_hour_volume)}
            </div>
        </div>
    `;
}

function toPercent(value) {
    if (value === undefined || value === null || value === "") return "N/A";
    const n = Number(value);
    if (Number.isNaN(n)) return String(value);
    return n <= 1 ? `${(n * 100).toFixed(2)}%` : `${n.toFixed(2)}%`;
}

function renderExplainableAI(result) {
    const xai = result.explainable_ai || {};
    const e = xai.explanation || {};
    const features = e.top_features || e.all_features || [];

    return `
        <div class="fg-section fg-model-section fg-xai">
            <div class="fg-section-title-row">
                <div><span class="fg-eyebrow">EXPLAINABLE AI</span><h3>Why did the model make this prediction?</h3></div>
                <span class="fg-badge">SHAP</span>
            </div>

            ${
                features.length
                ? `
                    <p class="fg-xai-description">
                        SHAP shows which features increased or decreased this flight's predicted delay risk.
                    </p>
                    <div class="fg-shap-list">
                        ${features.slice(0, 10).map(f => {
                            const positive = String(f.direction ?? "").toLowerCase().includes("increase");
                            const cls = positive ? "increase" : "decrease";
                            const arrow = positive ? "↑" : "↓";
                            return `
                                <div class="fg-shap-row ${cls}">
                                    <div class="fg-shap-feature">
                                        <strong>${escapeHtml(prettifyKey(f.feature))}</strong>
                                        <span>${arrow} ${escapeHtml(f.direction ?? "Neutral")}</span>
                                    </div>
                                    <div class="fg-shap-bar">
                                        <div class="fg-shap-fill" style="width:${shapWidth(f.impact)}%"></div>
                                    </div>
                                    <strong class="fg-shap-value">
                                        ${escapeHtml(formatNumber(f.shap_value ?? f.impact))}
                                    </strong>
                                </div>
                            `;
                        }).join("")}
                    </div>
                `
                : `<div class="fg-empty">SHAP explanation was not returned by the backend.</div>`
            }
        </div>
    `;
}

function shapWidth(value) {
    const n = Math.abs(Number(value));
    if (!Number.isFinite(n) || n === 0) return 0;
    return Math.min(100, Math.max(5, n * 100));
}

function renderMetricCard(key, value) {
    if (value === undefined || value === null || value === "") return "";
    return `
        <div class="fg-card">
            <span class="key">${escapeHtml(key)}</span>
            <span class="value">${escapeHtml(formatValue(value))}</span>
        </div>
    `;
}

function renderAdditionalBackendFields(result) {
    const excluded = new Set([
        "status","flight_details","prediction","prediction_label","delay_probability",
        "risk_level","threshold","model_1","model_2","explainable_ai"
    ]);

    const entries = Object.entries(result).filter(([key]) => !excluded.has(key));
    if (!entries.length) return "";

    return `
        <div class="fg-section">
            <div class="fg-section-title-row">
                <div><span class="fg-eyebrow">SYSTEM OUTPUT</span><h3>Additional Backend Results</h3></div>
            </div>
            <div class="fg-grid">
                ${entries.map(([key,value]) => renderDynamicField(key,value)).join("")}
            </div>
        </div>
    `;
}



/* =========================================================
   KNOWN FLIGHT DETAILS
   ========================================================= */

function renderKnownFlightDetails(flight) {
    const fields = {
        "Prediction": flight.prediction_label,
        "Risk Level": flight.risk_level,
        "Delay Probability": flight.delay_probability,
        "Time of Day": flight.time_of_day,
        "Scheduled Departure": formatTime(flight.scheduled_departure),
        "Scheduled Arrival": formatTime(flight.scheduled_arrival),
        "Scheduled Time": flight.scheduled_time,
        "Distance": flight.distance
    };

    return `
        <div class="fg-section">
            <h3>Prediction Summary</h3>

            <div class="fg-grid">
                ${Object.entries(fields)
                    .filter(([_, value]) => value !== undefined && value !== null)
                    .map(([key, value]) => `
                        <div class="fg-card">
                            <span class="key">${escapeHtml(key)}</span>
                            <span class="value">
                                ${escapeHtml(formatValue(value))}
                            </span>
                        </div>
                    `)
                    .join("")}
            </div>
        </div>
    `;
}

/* =========================================================
   ALL MODEL RESULTS
   =========================================================
   This is the important part.

   Instead of assuming only delay_probability/risk_level exist,
   the frontend walks through the complete backend response and
   displays additional fields automatically.

   Therefore fields such as:
       model_prediction
       model_probability
       probabilities
       confidence
       ensemble_result
       feature_importance
       explanation
       shap_values
       individual_model_results
       etc.
   can be displayed without hardcoding every possible field.
   ========================================================= */

function renderAllModelResults(flight) {
    const excluded = new Set([
        "airline",
        "flight_number",
        "origin",
        "destination",
        "route",
        "prediction_label",
        "risk_level",
        "delay_probability",
        "time_of_day",
        "scheduled_departure",
        "scheduled_arrival",
        "scheduled_time",
        "distance"
    ]);

    const additionalEntries = Object.entries(flight)
        .filter(([key]) => !excluded.has(key));

    if (!additionalEntries.length) {
        return `
            <div class="fg-section">
                <h3>Complete Model Output</h3>
                <div class="fg-empty">
                    The backend returned no additional model fields for this flight.
                </div>
            </div>
        `;
    }

    return `
        <div class="fg-section">
            <h3>Complete Model Output</h3>

            <div class="fg-grid">
                ${additionalEntries
                    .map(([key, value]) =>
                        renderDynamicField(key, value)
                    )
                    .join("")}
            </div>
        </div>
    `;
}

/* =========================================================
   DYNAMIC JSON/FIELD RENDERER
   ========================================================= */

function renderDynamicField(key, value) {
    const label = prettifyKey(key);

    if (value === null || value === undefined) {
        return `
            <div class="fg-card">
                <span class="key">${escapeHtml(label)}</span>
                <span class="value">N/A</span>
            </div>
        `;
    }

    if (typeof value === "object") {
        return `
            <div class="fg-card fg-model-card">
                <span class="key">${escapeHtml(label)}</span>

                <div class="fg-object">
                    ${renderObjectContent(value)}
                </div>
            </div>
        `;
    }

    return `
        <div class="fg-card fg-model-card">
            <span class="key">${escapeHtml(label)}</span>
            <span class="value">
                ${escapeHtml(formatValue(value))}
            </span>
        </div>
    `;
}

function renderObjectContent(value) {
    if (Array.isArray(value)) {
        if (!value.length) {
            return `<span class="value">Empty</span>`;
        }

        return `
            <div class="fg-grid">
                ${value.map((item, index) => `
                    <div class="fg-card">
                        <span class="key">Item ${index + 1}</span>
                        <span class="value">
                            ${escapeHtml(formatValue(item))}
                        </span>
                    </div>
                `).join("")}
            </div>
        `;
    }

    if (typeof value === "object") {
        return `
            <div class="fg-grid">
                ${Object.entries(value).map(([key, item]) =>
                    renderDynamicField(key, item)
                ).join("")}
            </div>
        `;
    }

    return escapeHtml(formatValue(value));
}

/* =========================================================
   SINGLE FLIGHT FORM
   ========================================================= */

document
    .getElementById("singleForm")
    .addEventListener("submit", async function(event) {

        event.preventDefault();

        const button = document.getElementById("singleButton");

        button.disabled = true;
        button.textContent = "Analyzing...";

        const departure =
            document.getElementById("s_departure").value;

        const arrival =
            document.getElementById("s_arrival").value;

        const departureParts = departure.split(":");
        const arrivalParts = arrival.split(":");

        const scheduledDeparture =
            Number(departureParts[0]) * 100 +
            Number(departureParts[1]);

        const scheduledArrival =
            Number(arrivalParts[0]) * 100 +
            Number(arrivalParts[1]);

        const data = {
            YEAR: Number(document.getElementById("s_year").value),
            MONTH: Number(document.getElementById("s_month").value),
            DAY: Number(document.getElementById("s_day").value),
            DAY_OF_WEEK: Number(document.getElementById("s_dow").value),

            AIRLINE:
                document.getElementById("s_airline")
                    .value
                    .trim()
                    .toUpperCase(),

            FLIGHT_NUMBER:
                Number(document.getElementById("s_flight").value),

            ORIGIN_AIRPORT:
                document.getElementById("s_origin")
                    .value
                    .trim()
                    .toUpperCase(),

            DESTINATION_AIRPORT:
                document.getElementById("s_destination")
                    .value
                    .trim()
                    .toUpperCase(),

            SCHEDULED_DEPARTURE: scheduledDeparture,

            SCHEDULED_TIME:
                Number(document.getElementById("s_scheduled").value),

            DISTANCE:
                Number(document.getElementById("s_distance").value),

            SCHEDULED_ARRIVAL: scheduledArrival
        };

        try {
            const response = await fetch("/api/predict", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(data)
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.message || "Prediction failed"
                );
            }

            /*
             * Pass the COMPLETE backend response to the renderer.
             * Nothing is discarded.
             */
            displaySingleResult(result);

        } catch(error) {
            console.error(error);

            const container =
                document.getElementById("singleResult");

            container.innerHTML = `
                <div class="fg-section">
                    <div class="fg-empty">
                        <strong>Prediction failed</strong><br>
                        ${escapeHtml(error.message)}
                    </div>
                </div>
            `;

            container.classList.remove("hidden");

        } finally {
            button.disabled = false;
            button.textContent = "Analyze Flight";
        }
    });

/* =========================================================
   SINGLE RESULT
   ========================================================= */

function displaySingleResult(result) {
    const container =
        document.getElementById("singleResult");

    /*
     * Some APIs return:
     * {
     *   flight_details: {...},
     *   delay_probability: ...,
     *   ...
     * }
     *
     * Others may wrap the result in a prediction/result/model field.
     * We support the direct format without changing the backend.
     */

    const flightDetails =
        result.flight_details || {};

    // Model 1 is the authoritative ML result for the single-flight view.
    // Some backend responses keep these values under result.model_1.
    const model1 = result.model_1 || {};

    const effectiveRisk =
        model1.risk_level ??
        result.risk_level ??
        "Unknown";

    const effectivePrediction =
        model1.prediction_label ??
        result.prediction_label ??
        "Prediction Available";

    const effectiveProbability =
        model1.delay_probability ??
        result.delay_probability;

    const riskClass =
        getRiskClass(effectiveRisk);

    const probability =
        formatProbability(effectiveProbability);

    const flightName =
        `${flightDetails.airline ?? result.airline ?? "Flight"}
         ${flightDetails.flight_number ?? result.flight_number ?? ""}`.trim();

    const origin =
        flightDetails.origin ??
        result.origin ??
        result.ORIGIN_AIRPORT ??
        "-";

    const destination =
        flightDetails.destination ??
        result.destination ??
        result.DESTINATION_AIRPORT ??
        "-";

    const timeOfDay =
        flightDetails.time_of_day ??
        result.time_of_day ??
        "-";

    container.innerHTML = `
        <div class="fg-results">

            <div class="fg-result-hero">

                <div>
                    <span class="fg-eyebrow">
                        AI Flight Risk Analysis
                    </span>

                    <h2 class="fg-result-title">
                        ${escapeHtml(flightName)}
                    </h2>

                    <p class="fg-result-subtitle">
                        ${escapeHtml(origin)}
                        →
                        ${escapeHtml(destination)}
                        ·
                        ${escapeHtml(timeOfDay)}
                    </p>

                    <span class="fg-status ${riskClass}">
                        ${escapeHtml(effectivePrediction)} ·
                        ${escapeHtml(effectiveRisk)}
                    </span>
                </div>

                <div class="fg-risk-ring ${riskClass}">
                    <span class="value">
                        ${escapeHtml(probability)}
                    </span>

                    <span class="label">
                        Delay Probability
                    </span>
                </div>

            </div>

            ${renderSingleKnownResults(result, flightDetails)}

            ${renderSingleModelResults(result)}
        </div>
    `;

    container.classList.remove("hidden");
}

/* =========================================================
   SINGLE KNOWN RESULTS
   ========================================================= */

function renderSingleKnownResults(result, flightDetails) {
    const model1 = result.model_1 || {};

    const fields = {
        "Prediction":
            model1.prediction_label ??
            result.prediction_label,

        "Risk Level":
            model1.risk_level ??
            result.risk_level,

        "Delay Probability":
            model1.delay_probability ??
            result.delay_probability,

        "Time of Day":
            flightDetails.time_of_day ??
            result.time_of_day,

        "Departure":
            formatTime(
                flightDetails.scheduled_departure ??
                result.scheduled_departure
            ),

        "Arrival":
            formatTime(
                flightDetails.scheduled_arrival ??
                result.scheduled_arrival
            ),

        "Scheduled Time":
            flightDetails.scheduled_time ??
            result.scheduled_time,

        "Distance":
            flightDetails.distance ??
            result.distance
    };

    return `
        <div class="fg-section">
            <h3>Prediction Summary</h3>

            <div class="fg-grid">
                ${Object.entries(fields)
                    .filter(([_, value]) =>
                        value !== undefined &&
                        value !== null &&
                        value !== ""
                    )
                    .map(([key, value]) => `
                        <div class="fg-card">
                            <span class="key">
                                ${escapeHtml(key)}
                            </span>

                            <span class="value">
                                ${escapeHtml(formatValue(value))}
                            </span>
                        </div>
                    `)
                    .join("")}
            </div>
        </div>
    `;
}

/* =========================================================
   SINGLE: COMPLETE BACKEND/MODEL RESPONSE
   ========================================================= */

function renderSingleModelResults(result) {
    /*
     * IMPORTANT:
     * Do NOT render the complete backend JSON recursively here.
     *
     * The previous implementation treated model_1, model_2,
     * explainable_ai and operational_recommendations as generic
     * objects. That produced the deeply nested cards visible in
     * the single-flight page.
     *
     * Render each AI component using its dedicated UI instead.
     */
    return `
        ${renderModel1(result)}
        ${renderModel2(result)}
        ${renderExplainableAI(result)}
        ${renderOperationalRecommendations(result)}
    `;
}

/* =========================================================
   UTILITY FUNCTIONS
   ========================================================= */

function getRiskClass(risk) {
    const value = String(risk ?? "").toLowerCase();

    if (value.includes("high")) {
        return "high";
    }

    if (value.includes("medium") || value.includes("moderate")) {
        return "medium";
    }

    return "low";
}

function formatProbability(value) {
    if (value === undefined || value === null || value === "") {
        return "N/A";
    }

    const number = Number(value);

    if (!Number.isNaN(number)) {
        return `${number}%`;
    }

    return String(value);
}
function formatNumber(value) {
    if (value === undefined || value === null || value === "") {
        return "N/A";
    }

    const number = Number(value);

    if (!Number.isFinite(number)) {
        return String(value);
    }

    return number.toFixed(2);
}

function formatTime(value) {
    if (value === undefined || value === null || value === "") {
        return "-";
    }

    const text = String(value);

    if (text.includes(":")) {
        return text;
    }

    const number = Number(value);

    if (Number.isNaN(number)) {
        return text;
    }

    let hours = Math.floor(number / 100);
    let minutes = number % 100;

    hours = String(hours).padStart(2, "0");
    minutes = String(minutes).padStart(2, "0");

    return `${hours}:${minutes}`;
}

function formatValue(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    if (typeof value === "object") {
        try {
            return JSON.stringify(value, null, 2);
        } catch {
            return String(value);
        }
    }

    if (typeof value === "boolean") {
        return value ? "Yes" : "No";
    }

    return String(value);
}


function prettifyKey(key) {
    return String(key)
        .replace(/_/g, " ")
        .replace(/([a-z])([A-Z])/g, "$1 $2")
        .replace(/\s+/g, " ")
        .trim()
        .replace(/\b\w/g, char => char.toUpperCase());
}

function safeDisplay(value, fallback) {
    return (
        value === undefined ||
        value === null ||
        value === ""
    )
        ? fallback
        : value;
}

function escapeHtml(value) {
    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

/* =========================================================
   DRAG & DROP
   ========================================================= */

const dropZone =
    document.getElementById("dropZone");

if (dropZone) {
    dropZone.addEventListener(
        "dragover",
        function(event) {
            event.preventDefault();
            dropZone.style.borderColor = "#2864d7";
        }
    );

    dropZone.addEventListener(
        "dragleave",
        function() {
            dropZone.style.borderColor = "#cdd4dd";
        }
    );

    dropZone.addEventListener(
        "drop",
        function(event) {
            event.preventDefault();

            dropZone.style.borderColor = "#cdd4dd";

            const files =
                event.dataTransfer.files;

            if (
                files.length &&
                files[0].name
                    .toLowerCase()
                    .endsWith(".csv")
            ) {
                selectedFile = files[0];

                const selected =
                    document.getElementById("selectedFile");

                selected.textContent =
                    "Selected: " + selectedFile.name;

                selected.classList.remove("hidden");
            }
        }
    );
}