
from flask import Flask, request, jsonify
import pandas as pd
import numpy as np
import io

app = Flask(__name__)

def custom_round_gst_rate(rate):
    try:
        return int(np.floor(float(rate) + 0.5))
    except:
        return 0

@app.route("/api/flipkart", methods=["POST"])
def process_flipkart():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "No file uploaded"}), 400

    try:
        xl = pd.ExcelFile(file)

        result = {
            "b2cs": [],
            "hsn": []
        }

        # -------- Section 7(B)(2) --------
        if "Section 7(B)(2) in GSTR-1" in xl.sheet_names:
            df = xl.parse("Section 7(B)(2) in GSTR-1")
            df["Aggregate Taxable Value Rs."] = pd.to_numeric(df["Aggregate Taxable Value Rs."], errors="coerce").fillna(0)
            df["IGST %"] = pd.to_numeric(df["IGST %"], errors="coerce").fillna(0)

            df["GST Rate"] = df["IGST %"].apply(custom_round_gst_rate)

            grouped = df.groupby(["Delivered State (PoS)", "GST Rate"])["Aggregate Taxable Value Rs."].sum().reset_index()
            grouped.columns = ["State", "GST Rate", "Taxable Value"]

            result["b2cs"] = grouped.to_dict(orient="records")

        # -------- Section 12 --------
        if "Section 12 in GSTR-1" in xl.sheet_names:
            df_hsn = xl.parse("Section 12 in GSTR-1")

            numeric_cols = [
                "Total Quantity in Nos.",
                "Total Taxable Value Rs.",
                "IGST Amount Rs.",
                "CGST Amount Rs.",
                "SGST Amount Rs."
            ]

            for col in numeric_cols:
                df_hsn[col] = pd.to_numeric(df_hsn[col], errors="coerce").fillna(0)

            df_hsn["GST Rate"] = np.where(
                df_hsn["Total Taxable Value Rs."] != 0,
                ((df_hsn["IGST Amount Rs."] + df_hsn["CGST Amount Rs."] + df_hsn["SGST Amount Rs."]) 
                 / df_hsn["Total Taxable Value Rs."]) * 100,
                0
            ).round().astype(int)

            grouped_hsn = df_hsn.groupby(["HSN Number", "GST Rate"]).agg(
                Quantity=("Total Quantity in Nos.", "sum"),
                Taxable_Value=("Total Taxable Value Rs.", "sum"),
                IGST=("IGST Amount Rs.", "sum"),
                CGST=("CGST Amount Rs.", "sum"),
                SGST=("SGST Amount Rs.", "sum")
            ).reset_index()

            result["hsn"] = grouped_hsn.to_dict(orient="records")

        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)
