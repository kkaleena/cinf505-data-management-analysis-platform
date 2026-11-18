import io
import pandas as pd
import streamlit as st
import Db
import Data_ops as ops
from Charts import make_chart, CHART_TYPES
from Data_ops import filter_data

st.set_page_config(page_title="Data Workbench", layout="wide")

# Session state
# Keep the original copy --> working with the copied excelsheet
for key, default in {"original": None, "working":None, "name":None, "last_result": None}.items():
    st.session_state.setdefault(key, default)

# User input (Selection buttons)
PAGES = ["1. Import", "2. Explore & Filter", "3. Check Data", "4. Clean Data",
         "5. Analyze", "6. Charts", "7. Export"]
page = st.sidebar.radio("Data Management and Analysis Platform", PAGES)
st.sidebar.subheader("Follow the Steps")
st.sidebar.subheader("Import -> Check -> Clean -> Analyze -> Charts -> Export")

# Starting Screen
def need_data():
    if st.session_state.working is None:
        st.info("Please import a file.")
        st.info("Follow step 1.")
        st.stop()
    return st.session_state.working

# Save the original file and work on the copy file
def load_into_session(name, df):
    st.session_state.original = df.copy()
    st.session_state.working = df.copy()
    st.session_state.name = name

# ============================ 1. IMPORT ============================
if page == PAGES[0]:
    st.title("Import your data")
    InputFile = st.file_uploader("Choose a CSV or Excel (.xlsx) file", type=None)
    if InputFile is not None:
        # Input the data to database file
        try:
            df = ops.read_file(InputFile)
            name = InputFile.name.rsplit(".", 1)[0]
            Db.save_dataset(name, df)
            load_into_session(name, df)
            st.success(f"Loaded '{InputFile.name}': {len(df)} rows, {len(df.columns)} columns.")
        except ValueError as e:
            st.error(str(e))
    saved = Db.list_datasets()
    # Design interface and button
    if saved:
        st.subheader("Or open a previously saved dataset")
        choice = st.selectbox("Saved datasets", saved)
        if st.button("Open"):
            load_into_session(choice, Db.load_dataset(choice))
            st.success(f"Opened '{choice}'.")
    if st.session_state.working is not None:
        st.subheader("Preview")
        st.dataframe(st.session_state.working.head(100))

# REMINDER: add save_dataset, list_datasets & load_dataset in Db file

# ============================ 2. EXPLORE & FILTER ============================
elif page == PAGES[1]:
    st.title("Explore & filter")
    df = need_data()
    # 1. choose which columns to display (Could be more than 1 column)
    cols = st.multiselect("Columns to show", list(df.columns), default=list(df.columns))
    view = df[cols] if cols else df # when user deselect all columns --> go back to full dataset

    # 2. Filter control
    c1, c2, c3 = st.columns(3)
    FiltCont = c1.selectbox("Filter column", ["(none)"] + list(view.columns))
    # only filter if the user picked a column
    if FiltCont != "(none)":
        numeric = pd.api.types.is_numeric_dtype(view[FiltCont]) # check data type
        conds = ([">", "<", "between", "equals", "is missing"] if numeric
                 else ["contains", "equals", "is missing"])
        cond = c2.selectbox("Condition", conds)
        # v and v2 hold the user's filter values (None until set)
        v = v2 = None
        if cond in (">", "<", "between"):
            # Number box, pre-filled with the column's minimum
            v = c3.number_input("Value", value=float(view[FiltCont].min()))
            if cond == "between":
                # Second box for the upper limit, pre-filled with the maximum
                v2 = c3.number_input("and", value=float(view[FiltCont].max()))
        elif cond in ("contains", "equals"):
            v = c3.text_input("Value")
        # Apply the filter using the logic in data_ops.py
        view = ops.filter_data(view, FiltCont, cond, v, v2)

    # 3. Sorting
    # Only sort the filtered rows
    sort_col = st.selectbox("Sort by", ["(none)"] + list(view.columns))
    if sort_col != "(none)":
        # Add buttons
        asc = st.radio("Order", ["Ascending", "Descending"], horizontal=True) == "Ascending"
        view = view.sort_values(sort_col, ascending=asc)

    # 4. Show results
    # Compare the filtered row count to the full dataset
    st.caption(f"Showing {len(view)} of {len(df)} rows")
    st.dataframe(view)

    # 5. keep te result (optional)
    # Students could use it in other pages
    if st.button("Keep this view as my working data"):
        # reset_index renumbers rows 0, 1, 2... after filtering/sorting
        st.session_state.working = view.reset_index(drop=True)
        st.success("Working data updated (original is untouched).")

# ============================ 3. CHECK DATA ============================
elif page == PAGES[2]:
    st.title("Check data quality")
    df = need_data()
    # This only FINDS problems. It never changes the data.
    report = ops.check_quality(df)

    st.subheader("Missing values")
    if len(report["missing"]):
        st.dataframe(report["missing"])
    else:
        st.success("No missing values.")

    st.subheader("Duplicate rows")
    if len(report["duplicates"]):
        st.warning(f"{len(report['duplicates'])} duplicate rows found.")
        st.dataframe(report["duplicates"])
    else:
        st.success("No duplicate rows.")

    st.subheader("Inconsistent text")
    if len(report["inconsistent"]):
        st.dataframe(report["inconsistent"])
    else:
        st.success("No inconsistent text.")

# ============================ 4. CLEAN DATA ============================
elif page == PAGES[3]:
    st.title("Clean data")
    df = need_data()
    st.caption("Fixes are applied to a copy. Your original upload is never changed.")

    # Show the message saved before the page reloaded
    if st.session_state.get("msg"):
        st.success(st.session_state.pop("msg"))

    # --- Duplicates ---
    st.subheader("Duplicates")
    if st.button("Remove duplicate rows"):
        st.session_state.working = ops.remove_duplicates(df)
        st.session_state.msg = "Duplicate rows removed."
        st.rerun()

    # --- Missing values ---
    st.subheader("Missing values")
    miss_cols = [c for c in df.columns if df[c].isna().any()]
    if miss_cols:
        col = st.selectbox("Column", miss_cols)
        methods = ["Remove rows", "Fill with most common values", "Fill with custom value"]
        if pd.api.types.is_numeric_dtype(df[col]):
            methods = ["Fill with mean", "Fill with median"] + methods
        method = st.selectbox("How to fix", methods)
        custom = st.text_input("Custom value") if method == "Fill with custom value" else None
        if st.button("Apply missing-value fix"):
            try:
                st.session_state.working = ops.handle_missing(df, col, method, custom)
                st.session_state.msg = f"Fixed missing values in '{col}'."
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    else:
        st.success("No missing values.")

    # --- Inconsistent text ---
    st.subheader("Inconsistent text")
    text_cols = list(df.select_dtypes(include=["object", "string"]).columns)
    if text_cols:
        tcol = st.selectbox("Text column", text_cols)
        case = st.selectbox("Make text", ["lower", "upper", "title"])
        if st.button("Standardize text"):
            st.session_state.working = ops.standardize(df, tcol, case)
            st.session_state.msg = f"Standardized '{tcol}'."
            st.rerun()

    # --- Reset / save ---
    c1, c2 = st.columns(2)
    if c1.button("Reset to original"):
        st.session_state.working = st.session_state.original.copy()
        st.session_state.msg = "Working data reset to the original."
        st.rerun()
    if c2.button("Save cleaned copy to database"):
        Db.save_dataset(f"{st.session_state.name}_cleaned", st.session_state.working)
        st.success("Saved.")

    st.subheader("Preview")
    st.dataframe(st.session_state.working.head(100))

# ============================ 5. ANALYZE ============================
elif page == PAGES[4]:
    st.title("Analyze data")
    df = need_data()
    num = list(df.select_dtypes(include="number").columns)
    kind = st.selectbox("Analysis", ["Summary statistics", "Correlation", "Group comparison"])
    result = None
    if kind in ("Summary statistics", "Correlation"):
        chosen = st.multiselect("Number columns", num, default=num)
        if chosen:
            if kind == "Summary statistics":
                result = ops.summary_stats(df, chosen)
            else:
                result = ops.correlation(df, chosen).reset_index()
    else:
        if not num:
            st.warning("No number columns available.")
        else:
            g = st.selectbox("Group by", list(df.columns))
            v = st.selectbox("Compare this number", num)
            s = st.selectbox("Statistic", ["mean", "median", "sum", "count", "min", "max"])
            result = ops.group_comparison(df, g, v, s)
    if result is not None:
        st.dataframe(result)
        st.session_state.last_result = result   # so it can be exported later

# ============================ 6. CHARTS ============================
elif page == PAGES[5]:
    st.title("Create a chart")
    df = need_data()
    num = list(df.select_dtypes(include="number").columns)
    kind = st.selectbox("Chart type", CHART_TYPES)
    x = st.selectbox("Variable" if kind == "Histogram" else "X variable",
                     num if kind == "Histogram" else list(df.columns))
    y = None
    if kind in ("Line", "Scatter"):
        y = st.selectbox("Y variable", num)
    elif kind in ("Bar", "Box Plot"):
        pick = st.selectbox("Y variable (optional)", ["(none)"] + num)
        y = None if pick == "(none)" else pick
    title = st.text_input("Chart title", f"{kind} chart")
    if st.button("Draw chart", type="primary"):
        try:
            st.pyplot(make_chart(df, kind, x, y, title))
        except Exception as e:
            st.error(f"Could not draw this chart with those variables ({e}).")

# ============================ 7. EXPORT ============================
elif page == PAGES[6]:
    st.title("Export")
    df = need_data()
    source = st.radio("What to export", ["Cleaned data", "Last analysis result"])
    data = df if source == "Cleaned data" else st.session_state.last_result
    if data is None:
        st.info("Run an analysis first (step 5).")
    else:
        fmt = st.radio("Format", ["CSV", "Excel (.xlsx)"], horizontal=True)
        base = st.session_state.name or "export"
        if fmt == "CSV":
            st.download_button("Download", data.to_csv(index=False).encode("utf-8"),
                               f"{base}.csv", "text/csv")
        else:
            buf = io.BytesIO()
            data.to_excel(buf, index=False)
            st.download_button("Download", buf.getvalue(), f"{base}.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
