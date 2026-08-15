from flask import Flask, request, jsonify, render_template
from catboost import CatBoostClassifier
import pandas as pd
import numpy as np
import os


app = Flask(__name__)


# ============================================================
# CONFIGURATION
# ============================================================

MODEL_PATH = "models/catboost_delay_model.cbm"

THRESHOLD = 0.40


# ============================================================
# LOAD CATBOOST MODEL
# ============================================================

model = CatBoostClassifier()

model.load_model(MODEL_PATH)

print("✓ CatBoost model loaded")


# ============================================================
# LOAD ANALYTICS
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
# CREATE PREDICTIONS
# ============================================================

def generate_predictions(original_df, model_df):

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
# HEALTH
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
            0.6114

    })


# ============================================================
# SINGLE FLIGHT PREDICTION
# ============================================================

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


        results = generate_predictions(
            original_df,
            model_df
        )


        result = results[0]


        return jsonify({

            "status":
                "success",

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

                "time_of_day":
                    result["time_of_day"]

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