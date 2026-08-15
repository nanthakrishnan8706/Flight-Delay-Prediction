let allFlights = [];

let selectedFile = null;


// =========================================================
// NAVIGATION
// =========================================================

function showDashboard() {

    document
        .getElementById("dashboardSection")
        .classList.remove("hidden");

    document
        .getElementById("singleSection")
        .classList.add("hidden");

}


function showSingleFlight() {

    document
        .getElementById("dashboardSection")
        .classList.add("hidden");

    document
        .getElementById("singleSection")
        .classList.remove("hidden");

}


function openUpload() {

    document
        .getElementById("uploadModal")
        .classList.remove("hidden");

}


function closeUpload() {

    document
        .getElementById("uploadModal")
        .classList.add("hidden");

}


function closeDetail() {

    document
        .getElementById("detailModal")
        .classList.add("hidden");

}


// =========================================================
// FILE SELECT
// =========================================================

function fileSelected() {

    const input =
        document.getElementById("csvFile");

    if (!input.files.length) {

        return;

    }


    selectedFile =
        input.files[0];


    const selected =
        document.getElementById("selectedFile");


    selected.textContent =
        "Selected: "
        + selectedFile.name;


    selected.classList.remove(
        "hidden"
    );

}


// =========================================================
// CSV UPLOAD
// =========================================================

async function uploadCSV() {

    const errorBox =
        document.getElementById("uploadError");


    errorBox.classList.add(
        "hidden"
    );


    if (!selectedFile) {

        errorBox.textContent =
            "Please select a CSV file.";

        errorBox.classList.remove(
            "hidden"
        );

        return;

    }


    const button =
        document.getElementById(
            "uploadButton"
        );


    button.disabled = true;

    button.textContent =
        "Analyzing flights...";


    const formData =
        new FormData();


    formData.append(
        "file",
        selectedFile
    );


    try {

        const response =
            await fetch(
                "/api/predict-batch",
                {

                    method: "POST",

                    body: formData

                }
            );


        const result =
            await response.json();


        if (!response.ok) {

            throw new Error(
                result.message
                || "Upload failed"
            );

        }


        // Save results

        allFlights =
            result.flights;


        // Close modal

        closeUpload();


        // Show dashboard

        showDashboard();


        // Render

        updateSummary(
            result
        );


        renderFlights(
            allFlights
        );


    } catch (error) {

        console.error(error);


        errorBox.textContent =
            error.message;


        errorBox.classList.remove(
            "hidden"
        );


    } finally {

        button.disabled =
            false;

        button.textContent =
            "Analyze Flights";

    }

}


// =========================================================
// UPDATE SUMMARY
// =========================================================

function updateSummary(result) {

    document.getElementById(
        "totalFlights"
    ).textContent =
        result.total_flights;


    document.getElementById(
        "delayedFlights"
    ).textContent =
        result.delayed;


    document.getElementById(
        "riskFlights"
    ).textContent =
        result.high_risk
        + result.medium_risk;


    document.getElementById(
        "onTimeFlights"
    ).textContent =
        result.on_time;


    document.getElementById(
        "flightCountText"
    ).textContent =

        result.total_flights
        + " flights analyzed by AI";

}


// =========================================================
// RENDER FLIGHTS
// =========================================================

function renderFlights(flights) {

    const container =
        document.getElementById(
            "flightTable"
        );


    const emptyState =
        document.getElementById(
            "emptyState"
        );


    if (!flights.length) {

        container.classList.add(
            "hidden"
        );

        emptyState.classList.remove(
            "hidden"
        );

        return;

    }


    emptyState.classList.add(
        "hidden"
    );

    container.classList.remove(
        "hidden"
    );


    container.innerHTML = "";


    flights.forEach(
        (flight, index) => {

            const row =
                document.createElement(
                    "div"
                );


            row.className =
                "flight-row";


            row.onclick =
                () => openDetail(
                    flight
                );


            const riskClass =
                flight.risk_level
                    .toLowerCase();


            const departure =
                formatTime(
                    flight.scheduled_departure
                );


            row.innerHTML = `

                <div class="flight-main">

                    <strong>
                        ${escapeHtml(
                            flight.airline
                        )}
                        ${flight.flight_number}
                    </strong>

                    <span>
                        Flight ${index + 1}
                    </span>

                </div>


                <div class="route">

                    <span class="airport">
                        ${escapeHtml(
                            flight.origin
                        )}
                    </span>

                    <span class="route-line"></span>

                    <span class="airport">
                        ${escapeHtml(
                            flight.destination
                        )}
                    </span>

                </div>


                <div class="flight-time">

                    Departure

                    <strong>
                        ${departure}
                    </strong>

                </div>


                <div>

                    <strong
                        class="risk-number ${riskClass}"
                    >

                        ${flight.delay_probability}%

                    </strong>

                </div>


                <div>

                    <span
                        class="status-pill ${riskClass}"
                    >

                        ${escapeHtml(
                            flight.risk_level
                        )}

                    </span>

                </div>

            `;


            container.appendChild(
                row
            );

        }
    );

}


// =========================================================
// SEARCH / FILTER
// =========================================================

function filterFlights() {

    const search =
        document.getElementById(
            "searchInput"
        )
        .value
        .toLowerCase();


    const filter =
        document.getElementById(
            "filterRisk"
        )
        .value;


    const filtered =
        allFlights.filter(
            flight => {

                const text = (

                    flight.airline
                    + " "
                    + flight.flight_number
                    + " "
                    + flight.origin
                    + " "
                    + flight.destination
                    + " "
                    + flight.route

                ).toLowerCase();


                const matchesSearch =
                    text.includes(
                        search
                    );


                let matchesFilter = true;


                if (
                    filter === "Delayed"
                    ||
                    filter === "On Time"
                ) {

                    matchesFilter =
                        flight.prediction_label
                        === filter;

                }

                else if (
                    filter === "High"
                    ||
                    filter === "Medium"
                    ||
                    filter === "Low"
                ) {

                    matchesFilter =
                        flight.risk_level
                        === filter;

                }


                return (

                    matchesSearch
                    &&
                    matchesFilter

                );

            }
        );


    renderFlights(
        filtered
    );

}


// =========================================================
// OPEN FLIGHT DETAIL
// =========================================================

function openDetail(flight) {

    const modal =
        document.getElementById(
            "detailModal"
        );


    const content =
        document.getElementById(
            "detailContent"
        );


    const riskClass =
        flight.risk_level
            .toLowerCase();


    const departure =
        formatTime(
            flight.scheduled_departure
        );


    const arrival =
        formatTime(
            flight.scheduled_arrival
        );


    content.innerHTML = `

        <div class="detail-top">

            <div>

                <div class="detail-flight">

                    ${escapeHtml(
                        flight.airline
                    )}
                    ${flight.flight_number}

                </div>

                <span class="detail-airline">

                    AI Flight Risk Analysis

                </span>

            </div>


            <span
                class="status-pill ${riskClass}"
            >

                ${escapeHtml(
                    flight.risk_level
                )}

            </span>

        </div>


        <div class="detail-route">

            <div class="detail-airport">

                <strong>
                    ${escapeHtml(
                        flight.origin
                    )}
                </strong>

                <span>
                    ${departure}
                </span>

            </div>


            <div class="detail-arrow">
                →
            </div>


            <div class="detail-airport">

                <strong>
                    ${escapeHtml(
                        flight.destination
                    )}
                </strong>

                <span>
                    ${arrival}
                </span>

            </div>

        </div>


        <div class="detail-risk">

            <div
                class="detail-risk-number ${riskClass}"
            >

                ${flight.delay_probability}%

            </div>

            <div class="detail-risk-label">

                Probability of 15+ minute delay

            </div>


            <div class="detail-status">

                ${escapeHtml(
                    flight.prediction_label
                )}

            </div>

        </div>


        <div class="detail-meta">

            <div>

                <span>
                    Time of Day
                </span>

                <strong>
                    ${escapeHtml(
                        flight.time_of_day
                    )}
                </strong>

            </div>


            <div>

                <span>
                    Departure
                </span>

                <strong>
                    ${departure}
                </strong>

            </div>


            <div>

                <span>
                    Arrival
                </span>

                <strong>
                    ${arrival}
                </strong>

            </div>

        </div>

    `;


    modal.classList.remove(
        "hidden"
    );

}


// =========================================================
// SINGLE FLIGHT FORM
// =========================================================

document
    .getElementById("singleForm")
    .addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();


            const button =
                document.getElementById(
                    "singleButton"
                );


            button.disabled =
                true;

            button.textContent =
                "Analyzing...";


            const departure =
                document.getElementById(
                    "s_departure"
                ).value;


            const arrival =
                document.getElementById(
                    "s_arrival"
                ).value;


            const departureParts =
                departure.split(":");


            const arrivalParts =
                arrival.split(":");


            const scheduledDeparture =

                Number(
                    departureParts[0]
                ) * 100

                +

                Number(
                    departureParts[1]
                );


            const scheduledArrival =

                Number(
                    arrivalParts[0]
                ) * 100

                +

                Number(
                    arrivalParts[1]
                );


            const data = {

                YEAR:
                    Number(
                        document.getElementById(
                            "s_year"
                        ).value
                    ),

                MONTH:
                    Number(
                        document.getElementById(
                            "s_month"
                        ).value
                    ),

                DAY:
                    Number(
                        document.getElementById(
                            "s_day"
                        ).value
                    ),

                DAY_OF_WEEK:
                    Number(
                        document.getElementById(
                            "s_dow"
                        ).value
                    ),

                AIRLINE:
                    document.getElementById(
                        "s_airline"
                    ).value
                    .trim()
                    .toUpperCase(),

                FLIGHT_NUMBER:
                    Number(
                        document.getElementById(
                            "s_flight"
                        ).value
                    ),

                ORIGIN_AIRPORT:
                    document.getElementById(
                        "s_origin"
                    ).value
                    .trim()
                    .toUpperCase(),

                DESTINATION_AIRPORT:
                    document.getElementById(
                        "s_destination"
                    ).value
                    .trim()
                    .toUpperCase(),

                SCHEDULED_DEPARTURE:
                    scheduledDeparture,

                SCHEDULED_TIME:
                    Number(
                        document.getElementById(
                            "s_scheduled"
                        ).value
                    ),

                DISTANCE:
                    Number(
                        document.getElementById(
                            "s_distance"
                        ).value
                    ),

                SCHEDULED_ARRIVAL:
                    scheduledArrival

            };


            try {

                const response =
                    await fetch(
                        "/api/predict",
                        {

                            method:
                                "POST",

                            headers: {

                                "Content-Type":
                                    "application/json"

                            },

                            body:
                                JSON.stringify(
                                    data
                                )

                        }
                    );


                const result =
                    await response.json();


                if (!response.ok) {

                    throw new Error(
                        result.message
                    );

                }


                displaySingleResult(
                    result
                );


            } catch(error) {

                alert(
                    "Prediction failed: "
                    + error.message
                );

            } finally {

                button.disabled =
                    false;

                button.textContent =
                    "Analyze Flight";

            }

        }
    );


// =========================================================
// DISPLAY SINGLE RESULT
// =========================================================

function displaySingleResult(result) {

    const container =
        document.getElementById(
            "singleResult"
        );


    const riskClass =
        result.risk_level
            .toLowerCase();


    container.innerHTML = `

        <div class="result-layout">


            <div class="result-details">

                <h2>

                    ${escapeHtml(
                        result.flight_details.airline
                    )}

                    Flight

                    ${result.flight_details.flight_number}

                </h2>


                <p>

                    ${escapeHtml(
                        result.flight_details.origin
                    )}

                    →

                    ${escapeHtml(
                        result.flight_details.destination
                    )}

                    ·

                    ${escapeHtml(
                        result.flight_details.time_of_day
                    )}

                </p>

            </div>


            <div class="result-risk">

                <div
                    class="result-risk-number ${riskClass}"
                >

                    ${result.delay_probability}%

                </div>


                <div class="result-risk-label">

                    Delay Probability

                </div>

            </div>


            <div>

                <span
                    class="status-pill ${riskClass}"
                >

                    ${escapeHtml(
                        result.prediction_label
                    )}

                </span>

            </div>


        </div>

    `;


    container.classList.remove(
        "hidden"
    );

}


// =========================================================
// TIME FORMAT
// =========================================================

function formatTime(value) {

    const number =
        Number(value);


    let hours =
        Math.floor(
            number / 100
        );


    let minutes =
        number % 100;


    hours =
        String(hours)
        .padStart(2, "0");


    minutes =
        String(minutes)
        .padStart(2, "0");


    return (
        hours
        + ":"
        + minutes
    );

}


// =========================================================
// HTML ESCAPE
// =========================================================

function escapeHtml(value) {

    return String(value)

        .replace(
            /&/g,
            "&amp;"
        )

        .replace(
            /</g,
            "&lt;"
        )

        .replace(
            />/g,
            "&gt;"
        )

        .replace(
            /"/g,
            "&quot;"
        )

        .replace(
            /'/g,
            "&#039;"
        );

}


// =========================================================
// DRAG & DROP
// =========================================================

const dropZone =
    document.getElementById(
        "dropZone"
    );


dropZone.addEventListener(
    "dragover",
    function(event) {

        event.preventDefault();

        dropZone.style.borderColor =
            "#2864d7";

    }
);


dropZone.addEventListener(
    "dragleave",
    function() {

        dropZone.style.borderColor =
            "#cdd4dd";

    }
);


dropZone.addEventListener(
    "drop",
    function(event) {

        event.preventDefault();


        dropZone.style.borderColor =
            "#cdd4dd";


        const files =
            event.dataTransfer.files;


        if (
            files.length
            &&
            files[0].name
                .toLowerCase()
                .endsWith(".csv")
        ) {

            selectedFile =
                files[0];


            document.getElementById(
                "selectedFile"
            ).textContent =
                "Selected: "
                + selectedFile.name;


            document.getElementById(
                "selectedFile"
            ).classList.remove(
                "hidden"
            );

        }

    }
);