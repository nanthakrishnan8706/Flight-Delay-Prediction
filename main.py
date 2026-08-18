from flask import Flask, request, jsonify, render_template
from catboost import CatBoostClassifier
import pandas as pd
import numpy as np
import os
import shap


app = Flask(__name__)


# ============================================================
# CONFIGURATION
# ============================================================

MODEL_PATH = "models/catboost_delay_model.cbm"

THRESHOLD = 0.40

MODEL_AUC = 0.6114


# ============================================================
# LOAD CATBOOST MODEL
# ============================================================

model = CatBoostClassifier()

model.load_model(MODEL_PATH)

print("✓ CatBoost model loaded")


# ============================================================
# LOAD ANALYTICS FILES
# ============================================================

def load_csv(filename):

    path = os.path.join(
        "analytics",
        filename
    )

    if os.path.exists(path):

        print(f"✓ Loaded {filename}")

        return pd.read_csv(
            path,
            low_memory=False
        )

    print(f"⚠ Missing {filename}")

    return pd.DataFrame()


airline_stats = load_csv(
    "airline_stats.csv"
)

airport_hour_stats = load_csv(
    "airport_hour_stats.csv"
)

cause_stats = load_csv(
    "cause_stats.csv"
)

destination_airport_stats = load_csv(
    "destination_airport_stats.csv"
)

hour_stats = load_csv(
    "hour_stats.csv"
)

month_stats = load_csv(
    "month_stats.csv"
)

origin_airport_stats = load_csv(
    "origin_airport_stats.csv"
)

route_stats = load_csv(
    "route_stats.csv"
)


# ============================================================
# LOAD FREQUENCY ENCODINGS
# ============================================================

def load_frequency_mapping(filename):

    path = os.path.join(
        "models",
        filename
    )

    if not os.path.exists(path):

        print(
            f"⚠ Missing frequency file: {filename}"
        )

        return {}

    df = pd.read_csv(
        path,
        index_col=0
    )

    mapping = df.iloc[:, 0].to_dict()

    print(
        f"✓ Loaded {filename}: "
        f"{len(mapping)} values"
    )

    return mapping


airline_frequency = load_frequency_mapping(
    "airline_frequency.csv"
)

origin_frequency = load_frequency_mapping(
    "origin_airport_frequency.csv"
)

destination_frequency = load_frequency_mapping(
    "destination_airport_frequency.csv"
)

route_frequency = load_frequency_mapping(
    "route_frequency.csv"
)


# ============================================================
# MODEL FEATURES
# ============================================================

FEATURE_COLUMNS = [

    "YEAR",

    "MONTH",

    "DAY",

    "DAY_OF_WEEK",

    "AIRLINE",

    "FLIGHT_NUMBER",

    "ORIGIN_AIRPORT",

    "DESTINATION_AIRPORT",

    "SCHEDULED_DEPARTURE",

    "SCHEDULED_TIME",

    "DISTANCE",

    "SCHEDULED_ARRIVAL",

    "DEPARTURE_HOUR",

    "DEPARTURE_MINUTE",

    "TIME_OF_DAY",

    "IS_WEEKEND",

    "ROUTE"
]


REQUIRED_INPUT_COLUMNS = [

    "YEAR",
    "MONTH",
    "DAY",
    "DAY_OF_WEEK",

    "AIRLINE",
    "FLIGHT_NUMBER",

    "ORIGIN_AIRPORT",
    "DESTINATION_AIRPORT",

    "SCHEDULED_DEPARTURE",

    "SCHEDULED_TIME",

    "DISTANCE",

    "SCHEDULED_ARRIVAL"
]


# ============================================================
# PREPROCESS FLIGHT DATA
# ============================================================

def preprocess_flights(df):

    df = df.copy()

    # --------------------------------------------------------
    # CHECK REQUIRED COLUMNS
    # --------------------------------------------------------

    missing = [

        col

        for col in REQUIRED_INPUT_COLUMNS

        if col not in df.columns

    ]

    if missing:

        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing)
        )


    # --------------------------------------------------------
    # KEEP ORIGINAL INFORMATION
    # --------------------------------------------------------

    df["ORIGINAL_AIRLINE"] = (
        df["AIRLINE"]
        .astype(str)
        .str.upper()
    )

    df["ORIGINAL_ORIGIN"] = (
        df["ORIGIN_AIRPORT"]
        .astype(str)
        .str.upper()
    )

    df["ORIGINAL_DESTINATION"] = (
        df["DESTINATION_AIRPORT"]
        .astype(str)
        .str.upper()
    )


    # --------------------------------------------------------
    # CLEAN AIRPORT / AIRLINE
    # --------------------------------------------------------

    df["AIRLINE"] = (
        df["AIRLINE"]
        .astype(str)
        .str.upper()
    )

    df["ORIGIN_AIRPORT"] = (
        df["ORIGIN_AIRPORT"]
        .astype(str)
        .str.upper()
    )

    df["DESTINATION_AIRPORT"] = (
        df["DESTINATION_AIRPORT"]
        .astype(str)
        .str.upper()
    )


    # --------------------------------------------------------
    # NUMERIC COLUMNS
    # --------------------------------------------------------

    numeric_columns = [

        "YEAR",
        "MONTH",
        "DAY",
        "DAY_OF_WEEK",
        "FLIGHT_NUMBER",
        "SCHEDULED_DEPARTURE",
        "SCHEDULED_TIME",
        "DISTANCE",
        "SCHEDULED_ARRIVAL"

    ]


    for col in numeric_columns:

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )


    # --------------------------------------------------------
    # REMOVE INVALID ROWS
    # --------------------------------------------------------

    df = df.dropna(
        subset=numeric_columns
    ).copy()


    # --------------------------------------------------------
    # CONVERT TO INTEGER
    # --------------------------------------------------------

    for col in numeric_columns:

        df[col] = df[col].astype(int)


    # --------------------------------------------------------
    # DEPARTURE HOUR
    # --------------------------------------------------------

    df["DEPARTURE_HOUR"] = (

        df["SCHEDULED_DEPARTURE"] // 100

    )


    # --------------------------------------------------------
    # DEPARTURE MINUTE
    # --------------------------------------------------------

    df["DEPARTURE_MINUTE"] = (

        df["SCHEDULED_DEPARTURE"] % 100

    )


    # --------------------------------------------------------
    # ROUTE
    # --------------------------------------------------------

    df["ORIGINAL_ROUTE"] = (

        df["ORIGINAL_ORIGIN"]

        + "_"

        + df["ORIGINAL_DESTINATION"]

    )


    df["ROUTE"] = df["ORIGINAL_ROUTE"]


    # --------------------------------------------------------
    # FREQUENCY ENCODING
    # --------------------------------------------------------

    df["AIRLINE"] = (

        df["AIRLINE"]
        .map(airline_frequency)
        .fillna(0)
        .astype(float)

    )


    df["ORIGIN_AIRPORT"] = (

        df["ORIGIN_AIRPORT"]
        .map(origin_frequency)
        .fillna(0)
        .astype(float)

    )


    df["DESTINATION_AIRPORT"] = (

        df["DESTINATION_AIRPORT"]
        .map(destination_frequency)
        .fillna(0)
        .astype(float)

    )


    df["ROUTE"] = (

        df["ROUTE"]
        .map(route_frequency)
        .fillna(0)
        .astype(float)

    )


    # --------------------------------------------------------
    # WEEKEND
    # --------------------------------------------------------

    df["IS_WEEKEND"] = (

        df["DAY_OF_WEEK"]
        .isin([6, 7])
        .astype(int)

    )


    # --------------------------------------------------------
    # TIME OF DAY
    # --------------------------------------------------------

    def get_time_of_day(hour):

        if hour < 6:

            return 0

        elif hour < 12:

            return 1

        elif hour < 18:

            return 2

        else:

            return 3


    df["TIME_OF_DAY"] = (

        df["DEPARTURE_HOUR"]
        .apply(get_time_of_day)
        .astype(int)

    )


    # --------------------------------------------------------
    # MODEL INPUT
    # --------------------------------------------------------

    model_df = df[
        FEATURE_COLUMNS
    ].copy()


    # --------------------------------------------------------
    # FINAL NUMERIC CONVERSION
    # --------------------------------------------------------

    for col in FEATURE_COLUMNS:

        model_df[col] = pd.to_numeric(
            model_df[col],
            errors="coerce"
        )


    model_df = model_df.fillna(0)


    return df, model_df


# ============================================================
# MODEL 2 — ANALYTICAL RISK ENGINE
# ============================================================

def get_analytics(
    airline,
    origin,
    destination,
    departure_hour,
    month
):

    route = f"{origin}_{destination}"

    result = {}


    # --------------------------------------------------------
    # AIRLINE ANALYTICS
    # --------------------------------------------------------

    if (
        not airline_stats.empty
        and "AIRLINE" in airline_stats.columns
    ):

        row = airline_stats[
            airline_stats["AIRLINE"]
            .astype(str)
            .str.upper()
            == str(airline).upper()
        ]

        if not row.empty:

            r = row.iloc[0]

            result["airline"] = {

                "flights":
                    int(r["flights"]),

                "delayed":
                    int(r["delayed"]),

                "delay_rate":
                    round(
                        float(r["delay_rate"]) * 100,
                        2
                    )

            }

    else:

        result["airline"] = {
            "status":
                "Airline identifier unavailable in analytics file"
        }


    # --------------------------------------------------------
    # ORIGIN AIRPORT
    # --------------------------------------------------------

    if not origin_airport_stats.empty:

        row = origin_airport_stats[

            origin_airport_stats[
                "ORIGIN_AIRPORT"
            ]
            .astype(str)
            == str(origin)

        ]

        if not row.empty:

            r = row.iloc[0]

            result["origin_airport"] = {

                "flights":
                    int(r["flights"]),

                "delayed":
                    int(r["delayed"]),

                "delay_rate":
                    round(
                        float(r["delay_rate"]) * 100,
                        2
                    )

            }


    # --------------------------------------------------------
    # DESTINATION AIRPORT
    # --------------------------------------------------------

    if not destination_airport_stats.empty:

        row = destination_airport_stats[

            destination_airport_stats[
                "DESTINATION_AIRPORT"
            ]
            .astype(str)
            == str(destination)

        ]

        if not row.empty:

            r = row.iloc[0]

            result["destination_airport"] = {

                "flights":
                    int(
                        r[
                            "DESTINATION_AIRPORT_FLIGHT_COUNT"
                        ]
                    ),

                "delay_rate":
                    round(
                        float(
                            r[
                                "DESTINATION_AIRPORT_DELAY_RATE"
                            ]
                        ) * 100,
                        2
                    )

            }


    # --------------------------------------------------------
    # ROUTE
    # --------------------------------------------------------

    if not route_stats.empty:

        row = route_stats[

            route_stats["ROUTE"]
            .astype(str)
            == route

        ]

        if not row.empty:

            r = row.iloc[0]

            result["route"] = {

                "flights":
                    int(
                        r["ROUTE_FLIGHT_COUNT"]
                    ),

                "delay_rate":
                    round(
                        float(
                            r["ROUTE_DELAY_RATE"]
                        ) * 100,
                        2
                    )

            }


    # --------------------------------------------------------
    # DEPARTURE HOUR
    # --------------------------------------------------------

    if not hour_stats.empty:

        row = hour_stats[

            hour_stats["DEPARTURE_HOUR"]
            == int(departure_hour)

        ]

        if not row.empty:

            r = row.iloc[0]

            result["departure_hour"] = {

                "flights":
                    int(
                        r[
                            "DEPARTURE_HOUR_FLIGHT_COUNT"
                        ]
                    ),

                "delay_rate":
                    round(
                        float(
                            r[
                                "DEPARTURE_HOUR_DELAY_RATE"
                            ]
                        ) * 100,
                        2
                    )

            }


    # --------------------------------------------------------
    # MONTH
    # --------------------------------------------------------

    if not month_stats.empty:

        row = month_stats[

            month_stats["MONTH"]
            == int(month)

        ]

        if not row.empty:

            r = row.iloc[0]

            result["month"] = {

                "flights":
                    int(
                        r["MONTH_FLIGHT_COUNT"]
                    ),

                "delay_rate":
                    round(
                        float(
                            r["MONTH_DELAY_RATE"]
                        ) * 100,
                        2
                    )

            }


    # --------------------------------------------------------
    # AIRPORT + HOUR FLIGHT VOLUME
    # --------------------------------------------------------

    if not airport_hour_stats.empty:

        row = airport_hour_stats[

            (
                airport_hour_stats[
                    "ORIGIN_AIRPORT"
                ]
                .astype(str)
                == str(origin)
            )

            &

            (
                airport_hour_stats[
                    "DEPARTURE_HOUR"
                ]
                == int(departure_hour)
            )

        ]

        if not row.empty:

            r = row.iloc[0]

            result["airport_hour_volume"] = int(

                r[
                    "AIRPORT_HOUR_FLIGHT_VOLUME"
                ]

            )


    return result


# ============================================================
# MODEL 2 — ANALYTICAL RISK SCORE
# ============================================================

def calculate_analytical_risk(analytics):

    rates = []


    for key in [

        "airline",
        "origin_airport",
        "destination_airport",
        "route",
        "departure_hour",
        "month"

    ]:

        if key not in analytics:

            continue


        data = analytics[key]


        if (
            isinstance(data, dict)
            and "delay_rate" in data
        ):

            rates.append(
                float(
                    data["delay_rate"]
                )
            )


    if not rates:

        return {

            "score": None,

            "level": "Unknown",

            "message":
                "Insufficient historical data"

        }


    average_rate = (

        sum(rates)
        / len(rates)

    )


    if average_rate < 15:

        level = "Low"

    elif average_rate < 25:

        level = "Medium"

    else:

        level = "High"


    return {

        "score":
            round(
                average_rate,
                2
            ),

        "level":
            level,

        "message":
            "Based on historical operational delay rates"

    }


# ============================================================
# SHAP — EXPLAINABLE AI
# ============================================================

try:

    shap_explainer = shap.TreeExplainer(
        model
    )

    SHAP_AVAILABLE = True

    print("✓ SHAP explainer initialized")

except Exception as e:

    shap_explainer = None

    SHAP_AVAILABLE = False

    print(
        "⚠ SHAP initialization failed:",
        str(e)
    )


def generate_shap_explanation(
    model_df
):

    if not SHAP_AVAILABLE:

        return {

            "available": False,

            "message":
                "SHAP is not available"

        }


    try:

        shap_values = (

            shap_explainer.shap_values(
                model_df
            )

        )


        # ----------------------------------------------------
        # Handle different SHAP output formats
        # ----------------------------------------------------

        if isinstance(
            shap_values,
            list
        ):

            values = np.asarray(
                shap_values[-1]
            )[0]

        else:

            values = np.asarray(
                shap_values
            )


            if values.ndim == 3:

                values = values[0, :, -1]

            elif values.ndim == 2:

                values = values[0]


        # ----------------------------------------------------
        # Protect against extra SHAP base-value column
        # ----------------------------------------------------

        if len(values) > len(FEATURE_COLUMNS):

            values = values[
                :len(FEATURE_COLUMNS)
            ]


        # ----------------------------------------------------
        # Build feature explanation
        # ----------------------------------------------------

        explanations = []


        for feature, value in zip(
            FEATURE_COLUMNS,
            values
        ):

            value = float(value)


            if value > 0:

                direction = "Increases delay risk"

            elif value < 0:

                direction = "Decreases delay risk"

            else:

                direction = "Neutral"


            explanations.append({

                "feature":
                    feature,

                "shap_value":
                    round(
                        value,
                        6
                    ),

                "impact":
                    round(
                        abs(value),
                        6
                    ),

                "direction":
                    direction

            })


        # ----------------------------------------------------
        # Sort by absolute impact
        # ----------------------------------------------------

        explanations.sort(

            key=lambda x:
                x["impact"],

            reverse=True

        )


        return {

            "available":
                True,

            "top_features":
                explanations[:10],

            "all_features":
                explanations

        }


    except Exception as e:

        return {

            "available":
                False,

            "message":
                str(e)

        }


# ============================================================
# CREATE PREDICTIONS
# ============================================================

def generate_predictions(
    original_df,
    model_df
):

    probabilities = (

        model.predict_proba(
            model_df
        )[:, 1]

    )


    results = []


    for i, probability in enumerate(
        probabilities
    ):

        probability = float(
            probability
        )


        prediction = int(

            probability >= THRESHOLD

        )


        # ----------------------------------------------------
        # RISK LEVEL
        # ----------------------------------------------------

        if probability >= 0.70:

            risk_level = "High"

        elif probability >= 0.40:

            risk_level = "Medium"

        else:

            risk_level = "Low"


        # ----------------------------------------------------
        # TIME OF DAY
        # ----------------------------------------------------

        hour = int(

            original_df[
                "DEPARTURE_HOUR"
            ].iloc[i]

        )


        if hour < 6:

            time_of_day = "Night"

        elif hour < 12:

            time_of_day = "Morning"

        elif hour < 18:

            time_of_day = "Afternoon"

        else:

            time_of_day = "Evening"


        # ----------------------------------------------------
        # FLIGHT RESULT
        # ----------------------------------------------------

        results.append({

            "index":
                int(i),

            "airline":
                str(
                    original_df[
                        "ORIGINAL_AIRLINE"
                    ].iloc[i]
                ),

            "flight_number":
                int(
                    original_df[
                        "FLIGHT_NUMBER"
                    ].iloc[i]
                ),

            "origin":
                str(
                    original_df[
                        "ORIGINAL_ORIGIN"
                    ].iloc[i]
                ),

            "destination":
                str(
                    original_df[
                        "ORIGINAL_DESTINATION"
                    ].iloc[i]
                ),

            "route":
                str(
                    original_df[
                        "ORIGINAL_ROUTE"
                    ].iloc[i]
                ),

            "departure_hour":
                hour,

            "scheduled_departure":
                int(
                    original_df[
                        "SCHEDULED_DEPARTURE"
                    ].iloc[i]
                ),

            "scheduled_arrival":
                int(
                    original_df[
                        "SCHEDULED_ARRIVAL"
                    ].iloc[i]
                ),

            "time_of_day":
                time_of_day,

            "month":
                int(
                    original_df[
                        "MONTH"
                    ].iloc[i]
                ),

            "day":
                int(
                    original_df[
                        "DAY"
                    ].iloc[i]
                ),

            # ----------------------------------------------------
            # RAW INPUT FIELDS
            # Keep these in the batch response so the frontend
            # can send a complete flight back to /api/predict.
            # This is required for Model 2 + SHAP.
            # ----------------------------------------------------
            "YEAR":
                int(
                    original_df[
                        "YEAR"
                    ].iloc[i]
                ),

            "MONTH":
                int(
                    original_df[
                        "MONTH"
                    ].iloc[i]
                ),

            "DAY":
                int(
                    original_df[
                        "DAY"
                    ].iloc[i]
                ),

            "DAY_OF_WEEK":
                int(
                    original_df[
                        "DAY_OF_WEEK"
                    ].iloc[i]
                ),

            "AIRLINE":
                str(
                    original_df[
                        "ORIGINAL_AIRLINE"
                    ].iloc[i]
                ),

            "FLIGHT_NUMBER":
                int(
                    original_df[
                        "FLIGHT_NUMBER"
                    ].iloc[i]
                ),

            "ORIGIN_AIRPORT":
                str(
                    original_df[
                        "ORIGINAL_ORIGIN"
                    ].iloc[i]
                ),

            "DESTINATION_AIRPORT":
                str(
                    original_df[
                        "ORIGINAL_DESTINATION"
                    ].iloc[i]
                ),

            "SCHEDULED_DEPARTURE":
                int(
                    original_df[
                        "SCHEDULED_DEPARTURE"
                    ].iloc[i]
                ),

            "SCHEDULED_TIME":
                int(
                    original_df[
                        "SCHEDULED_TIME"
                    ].iloc[i]
                ),

            "DISTANCE":
                int(
                    original_df[
                        "DISTANCE"
                    ].iloc[i]
                ),

            "SCHEDULED_ARRIVAL":
                int(
                    original_df[
                        "SCHEDULED_ARRIVAL"
                    ].iloc[i]
                ),

            "delay_probability":
                round(
                    probability * 100,
                    2
                ),

            "prediction":
                prediction,

            "prediction_label":

                "Delayed"

                if prediction == 1

                else "On Time",

            "risk_level":
                risk_level,

            "threshold":
                THRESHOLD

        })


    return results


# ============================================================
# HOME
# ============================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )


# ============================================================
# HEALTH CHECK
# ============================================================

@app.route("/api/health")
def health():

    return jsonify({

        "status":
            "healthy",

        "model_loaded":
            model is not None,

        "model":
            "CatBoost",

        "model_auc":
            MODEL_AUC,

        "model_2":
            "Historical Analytical Risk Engine",

        "explainable_ai":
            "SHAP",

        "shap_available":
            SHAP_AVAILABLE

    })


# ============================================================
# SINGLE FLIGHT PREDICTION
# ============================================================
# ============================================================
# AI OPERATIONAL RECOMMENDATION ENGINE
# ============================================================

def generate_operational_recommendations(
    model1,
    model2,
    shap_data
):
    """
    Converts prediction + historical analytics + SHAP
    into actionable airline operational recommendations.
    """

    recommendations = []
    priority = "NORMAL"

    # --------------------------------------------------------
    # MODEL 1: ML DELAY PROBABILITY
    # --------------------------------------------------------

    probability = model1.get(
        "delay_probability",
        0
    )

    try:
        probability = float(probability)
    except:
        probability = 0

    # --------------------------------------------------------
    # MODEL 2: HISTORICAL RISK
    # --------------------------------------------------------

    analytical_risk = model2.get(
        "analytical_risk",
        {}
    )

    risk_level = analytical_risk.get(
        "level",
        "Unknown"
    )

    risk_score = analytical_risk.get(
        "score",
        0
    )

    try:
        risk_score = float(risk_score)
    except:
        risk_score = 0

    analytics = model2.get(
        "analytics",
        {}
    )

    # --------------------------------------------------------
    # HIGH ML PROBABILITY
    # --------------------------------------------------------

    if probability >= 60:

        priority = "HIGH"

        recommendations.append(
            "Increase operational monitoring for this flight."
        )

        recommendations.append(
            "Verify aircraft readiness and turnaround status "
            "before scheduled departure."
        )

        recommendations.append(
            "Prepare passenger communication procedures "
            "in case the delay probability increases."
        )

    elif probability >= 40:

        priority = "MEDIUM"

        recommendations.append(
            "Monitor the flight closely before departure."
        )

        recommendations.append(
            "Verify aircraft turnaround and ground handling "
            "status."
        )

    else:

        recommendations.append(
            "Continue normal operational monitoring."
        )

    # --------------------------------------------------------
    # HISTORICAL ROUTE RISK
    # --------------------------------------------------------

    route = analytics.get(
        "route",
        {}
    )

    route_rate = route.get(
        "delay_rate",
        0
    )

    try:
        route_rate = float(route_rate)
    except:
        route_rate = 0

    if route_rate >= 40:

        priority = "HIGH"

        recommendations.append(
            "The selected route has historically high delay "
            "rates. Closely monitor operational conditions "
            "on this route."
        )

    elif route_rate >= 25:

        if priority == "NORMAL":
            priority = "MEDIUM"

        recommendations.append(
            "The selected route shows elevated historical "
            "delay risk. Increase route-level monitoring."
        )

    # --------------------------------------------------------
    # ORIGIN AIRPORT RISK
    # --------------------------------------------------------

    origin = analytics.get(
        "origin_airport",
        {}
    )

    origin_rate = origin.get(
        "delay_rate",
        0
    )

    try:
        origin_rate = float(origin_rate)
    except:
        origin_rate = 0

    if origin_rate >= 30:

        priority = "HIGH"

        recommendations.append(
            "Origin airport has elevated historical delay "
            "rates. Coordinate closely with ground operations."
        )

    # --------------------------------------------------------
    # DESTINATION AIRPORT RISK
    # --------------------------------------------------------

    destination = analytics.get(
        "destination_airport",
        {}
    )

    destination_rate = destination.get(
        "delay_rate",
        0
    )

    try:
        destination_rate = float(destination_rate)
    except:
        destination_rate = 0

    if destination_rate >= 30:

        recommendations.append(
            "Destination airport shows elevated historical "
            "delay risk. Monitor downstream operational "
            "conditions."
        )

    # --------------------------------------------------------
    # DEPARTURE HOUR RISK
    # --------------------------------------------------------

    departure_hour = analytics.get(
        "departure_hour",
        {}
    )

    hour_rate = departure_hour.get(
        "delay_rate",
        0
    )

    try:
        hour_rate = float(hour_rate)
    except:
        hour_rate = 0

    if hour_rate >= 30:

        if priority == "NORMAL":
            priority = "MEDIUM"

        recommendations.append(
            "Departure time falls within a historically "
            "high-delay period. Prioritize turnaround "
            "activities before departure."
        )

    # --------------------------------------------------------
    # SHAP-BASED RECOMMENDATIONS
    # --------------------------------------------------------

    explanation = (
        shap_data.get("explanation", {})
        if isinstance(shap_data, dict)
        else {}
    )

    top_features = explanation.get(
        "top_features",
        []
    )

    for feature in top_features[:5]:

        feature_name = str(
            feature.get("feature", "")
        ).upper()

        direction = str(
            feature.get("direction", "")
        ).lower()

        # Only use features that INCREASE risk
        if "increase" not in direction:
            continue

        if feature_name == "DEPARTURE_HOUR":

            recommendations.append(
                "SHAP indicates departure timing is "
                "contributing to increased delay risk. "
                "Prioritize pre-departure turnaround activities."
            )

        elif feature_name == "AIRLINE":

            recommendations.append(
                "SHAP indicates airline-specific operational "
                "patterns are contributing to the prediction. "
                "Review airline operational performance."
            )

        elif feature_name == "ORIGIN_AIRPORT":

            recommendations.append(
                "SHAP identifies the origin airport as a "
                "risk contributor. Increase ground-operation "
                "monitoring."
            )

        elif feature_name == "DESTINATION_AIRPORT":

            recommendations.append(
                "SHAP identifies the destination airport as "
                "a risk contributor. Monitor downstream "
                "airport conditions."
            )

        elif feature_name == "ROUTE":

            recommendations.append(
                "SHAP identifies the route as a risk "
                "contributor. Closely monitor route-specific "
                "operational conditions."
            )

    # --------------------------------------------------------
    # REMOVE DUPLICATES
    # --------------------------------------------------------

    recommendations = list(
        dict.fromkeys(recommendations)
    )

    # --------------------------------------------------------
    # FINAL MESSAGE
    # --------------------------------------------------------

    if probability >= 60 and risk_score >= 25:

        summary = (
            "High-priority operational attention is "
            "recommended because both ML prediction and "
            "historical analytics indicate elevated delay risk."
        )

    elif probability >= 40 or risk_score >= 20:

        summary = (
            "Moderate operational attention is recommended "
            "because one or more risk indicators are elevated."
        )

    else:

        summary = (
            "Current indicators do not suggest significant "
            "operational intervention is required."
        )

    return {
        "priority": priority,
        "summary": summary,
        "recommendations": recommendations
    }

@app.route(
    "/api/predict",
    methods=["POST"]
)
def predict():

    try:

        data = request.get_json()


        if not data:

            return jsonify({

                "status":
                    "error",

                "message":
                    "No JSON data received"

            }), 400


        input_df = pd.DataFrame(
            [data]
        )


        original_df, model_df = (
            preprocess_flights(
                input_df
            )
        )


        if len(model_df) == 0:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Invalid flight data"

            }), 400


        # ----------------------------------------------------
        # MODEL 1 — CATBOOST
        # ----------------------------------------------------

        results = generate_predictions(
            original_df,
            model_df
        )

        result = results[0]

        # ----------------------------------------------------
        # MODEL 2 — HISTORICAL ANALYTICS
        # ----------------------------------------------------

        analytics = get_analytics(
            airline=result["airline"],
            origin=result["origin"],
            destination=result["destination"],
            departure_hour=result["departure_hour"],
            month=result["month"]
        )

        analytical_risk = calculate_analytical_risk(
            analytics
        )

        # ----------------------------------------------------
        # SHAP EXPLANATION
        # ----------------------------------------------------

        shap_explanation = generate_shap_explanation(
            model_df
        )

        # ----------------------------------------------------
        # BUILD THE THREE RESULTS FIRST
        # ----------------------------------------------------
        # The old version called the recommendation engine here
        # using result["model_1"], result["model_2"] and
        # result["explainable_ai"]. Those keys do not exist inside
        # result because generate_predictions() only returns the
        # flight-level prediction fields. That caused the frontend
        # error: Detailed analysis request failed: 'model_1'.

        model1_result = {
            "name": "CatBoost",
            "prediction": result["prediction"],
            "prediction_label": result["prediction_label"],
            "delay_probability": result["delay_probability"],
            "risk_level": result["risk_level"],
            "threshold": result["threshold"],
            "roc_auc": MODEL_AUC
        }

        model2_result = {
            "name": "Historical Analytical Risk Engine",
            "analytical_risk": analytical_risk,
            "analytics": analytics
        }

        shap_result = {
            "method": "SHAP",
            "explanation": shap_explanation
        }

        # ----------------------------------------------------
        # NEW FEATURE — AI OPERATIONAL RECOMMENDATIONS
        # ----------------------------------------------------

        operational_recommendations = (
            generate_operational_recommendations(
                model1_result,
                model2_result,
                shap_result
            )
        )


        # ----------------------------------------------------
        # FINAL RESPONSE
        # ----------------------------------------------------

        return jsonify({

            "status":
                "success",
            # ================================================
            # MODEL 1
            # ================================================

            "model_1": {

                "name":
                    "CatBoost",

                "prediction":
                    result["prediction"],

                "prediction_label":
                    result["prediction_label"],

                "delay_probability":
                    result["delay_probability"],

                "risk_level":
                    result["risk_level"],

                "threshold":
                    result["threshold"],

                "roc_auc":
                    MODEL_AUC

            },


            # ================================================
            # MODEL 2
            # ================================================

            "model_2": {

                "name":
                    "Historical Analytical Risk Engine",

                "analytical_risk":
                    analytical_risk,

                "analytics":
                    analytics

            },


            # ================================================
            # EXPLAINABLE AI
            # ================================================

            "explainable_ai": {

                "method":
                    "SHAP",

                "explanation":
                    shap_explanation

            },
            "operational_recommendations":
                operational_recommendations,


            # ================================================
            # FLIGHT DETAILS
            # ================================================

            "flight_details": {

                "airline":
                    result["airline"],

                "flight_number":
                    result["flight_number"],

                "origin":
                    result["origin"],

                "destination":
                    result["destination"],

                "route":
                    result["route"],

                "departure_hour":
                    result["departure_hour"],

                "scheduled_departure":
                    result["scheduled_departure"],

                "scheduled_arrival":
                    result["scheduled_arrival"],

                "time_of_day":
                    result["time_of_day"],

                "month":
                    result["month"],

                "day":
                    result["day"]

            }

        })


    except Exception as e:

        print(
            "Prediction error:",
            str(e)
        )


        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# SHAP EXPLANATION ENDPOINT
# ============================================================

@app.route(
    "/api/explain",
    methods=["POST"]
)
def explain():

    try:

        data = request.get_json()


        if not data:

            return jsonify({

                "status":
                    "error",

                "message":
                    "No JSON data received"

            }), 400


        input_df = pd.DataFrame(
            [data]
        )


        original_df, model_df = (
            preprocess_flights(
                input_df
            )
        )


        if len(model_df) == 0:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Invalid flight data"

            }), 400


        probabilities = (

            model.predict_proba(
                model_df
            )[:, 1]

        )


        probability = float(
            probabilities[0]
        )


        prediction = int(

            probability >= THRESHOLD

        )


        explanation = (
            generate_shap_explanation(
                model_df
            )
        )


        return jsonify({

            "status":
                "success",

            "prediction":
                prediction,

            "prediction_label":

                "Delayed"

                if prediction == 1

                else "On Time",

            "delay_probability":
                round(
                    probability * 100,
                    2
                ),

            "threshold":
                THRESHOLD,

            "method":
                "SHAP",

            "explanation":
                explanation

        })


    except Exception as e:

        print(
            "SHAP error:",
            str(e)
        )


        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# ANALYTICS — DELAY CAUSES
# ============================================================

@app.route(
    "/api/analytics/causes"
)
def delay_causes():

    try:

        if cause_stats.empty:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Cause analytics unavailable"

            }), 404


        return jsonify({

            "status":
                "success",

            "data":
                cause_stats.to_dict(
                    orient="records"
                )

        })


    except Exception as e:

        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# ANALYTICS — AIRLINES
# ============================================================

@app.route(
    "/api/analytics/airlines"
)
def airline_analytics():

    try:

        if airline_stats.empty:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Airline analytics unavailable"

            }), 404


        return jsonify({

            "status":
                "success",

            "data":
                airline_stats.to_dict(
                    orient="records"
                )

        })


    except Exception as e:

        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# ANALYTICS — MONTH
# ============================================================

@app.route(
    "/api/analytics/monthly"
)
def monthly_analytics():

    try:

        if month_stats.empty:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Monthly analytics unavailable"

            }), 404


        return jsonify({

            "status":
                "success",

            "data":
                month_stats.to_dict(
                    orient="records"
                )

        })


    except Exception as e:

        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# ANALYTICS — DEPARTURE HOUR
# ============================================================

@app.route(
    "/api/analytics/hours"
)
def hour_analytics():

    try:

        if hour_stats.empty:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Hour analytics unavailable"

            }), 404


        return jsonify({

            "status":
                "success",

            "data":
                hour_stats.to_dict(
                    orient="records"
                )

        })


    except Exception as e:

        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# ANALYTICS — ROUTES
# ============================================================

@app.route(
    "/api/analytics/routes"
)
def route_analytics():

    try:

        if route_stats.empty:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Route analytics unavailable"

            }), 404


        return jsonify({

            "status":
                "success",

            "data":
                route_stats.to_dict(
                    orient="records"
                )

        })


    except Exception as e:

        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# BATCH CSV PREDICTION
# ============================================================

@app.route(
    "/api/predict-batch",
    methods=["POST"]
)
def predict_batch():

    try:

        # ----------------------------------------------------
        # CHECK FILE
        # ----------------------------------------------------

        if "file" not in request.files:

            return jsonify({

                "status":
                    "error",

                "message":
                    "No CSV file uploaded"

            }), 400


        file = request.files["file"]


        if file.filename == "":

            return jsonify({

                "status":
                    "error",

                "message":
                    "No file selected"

            }), 400


        if not file.filename.lower().endswith(
            ".csv"
        ):

            return jsonify({

                "status":
                    "error",

                "message":
                    "Please upload a CSV file"

            }), 400


        # ----------------------------------------------------
        # READ CSV
        # ----------------------------------------------------

        df = pd.read_csv(
            file,
            low_memory=False
        )


        print(
            f"Batch upload received: "
            f"{len(df)} rows"
        )


        # ----------------------------------------------------
        # LIMIT FOR SAFETY
        # ----------------------------------------------------

        if len(df) > 5000:

            return jsonify({

                "status":
                    "error",

                "message":
                    "Maximum 5000 flights per upload"

            }), 400


        # ----------------------------------------------------
        # PREPROCESS
        # ----------------------------------------------------

        original_df, model_df = (
            preprocess_flights(
                df
            )
        )


        # ----------------------------------------------------
        # PREDICT
        # ----------------------------------------------------

        results = generate_predictions(
            original_df,
            model_df
        )


        # ----------------------------------------------------
        # SUMMARY
        # ----------------------------------------------------

        total = len(results)


        delayed = sum(

            r["prediction"] == 1

            for r in results

        )


        on_time = total - delayed


        high_risk = sum(

            r["risk_level"] == "High"

            for r in results

        )


        medium_risk = sum(

            r["risk_level"] == "Medium"

            for r in results

        )


        low_risk = sum(

            r["risk_level"] == "Low"

            for r in results

        )


        # ----------------------------------------------------
        # RESPONSE
        # ----------------------------------------------------

        return jsonify({

            "status":
                "success",

            "total_flights":
                total,

            "delayed":
                delayed,

            "on_time":
                on_time,

            "high_risk":
                high_risk,

            "medium_risk":
                medium_risk,

            "low_risk":
                low_risk,

            "threshold":
                THRESHOLD,

            "flights":
                results

        })


    except Exception as e:

        print(
            "Batch prediction error:",
            str(e)
        )


        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 400


# ============================================================
# RUN SERVER
# ============================================================

if __name__ == "__main__":

    app.run(

        debug=True,

        host="127.0.0.1",

        port=5000

    )