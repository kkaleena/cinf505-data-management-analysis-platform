import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt   # used to close each chart after drawing, to free memory
import Db
import Data_ops as ops
from Charts import make_chart, CHART_TYPES
# from Data_ops import filter_data
# import io

st.set_page_config(page_title="Data Workbench", layout="wide")

# Add plain-language labels and short help text used on the pages below
COND_LABELS = {">": "is greater than", "<": "is less than", "between": "is between",
               "equals": "equals", "contains": "contains", "is missing": "is missing"}
ANALYSIS_HELP = {
    "Summary statistics": "Count, average, spread, smallest and largest value for each number column you pick.",
    "Correlation": "Shows whether two number columns move together. 1 = move together, -1 = move opposite, 0 = no link.",
    "Group comparison": "Compares a number across groups, for example the average score for each major.",
    "Frequency table": "Counts how many times each value appears in a column.",
    "Find outliers": "Finds values that are unusually high or low compared with the rest of the column.",
}
CHART_HELP = {
    "Bar": "Compares categories. Pick a number column to show the average, or leave it empty to count rows.",
    "Line": "Shows how a number changes across another column, such as time.",
    "Histogram": "Shows how often values fall into each range.",
    "Scatter": "Shows the link between two number columns.",
    "Box Plot": "Shows the spread of a number, and its outliers, for each group.",
    "Pie": "Shows the share of rows in each category. Works best with 8 or fewer categories.",
    "Heatmap": "Shows the correlation between several number columns as colored squares.",
}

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

# Show which dataset is loaded, so the student always knows what they are working on
if st.session_state.working is not None:
    st.sidebar.caption(f"Working on: {st.session_state.name} "
                       f"({len(st.session_state.working)} rows, {len(st.session_state.working.columns)} columns)")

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
    # Add short help text
    st.caption("Start here. Upload a CSV or Excel (.xlsx) file. The first row should hold the column names, "
               "and each row should be one record.")
    InputFile = st.file_uploader("Choose a CSV or Excel (.xlsx) file", type=None,
                                 help="Your original file is never changed.")   # CHANGED: added help text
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
    st.caption("Choose the columns you want to see, then filter or sort the rows. "
               "This only changes what is shown, unless you click 'Keep this view' at the bottom.")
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
        # CHANGED (Next step 4): same options, but shown in plain words (for example "is greater than" instead of ">")
        cond = c2.selectbox("Condition", conds, format_func=lambda c: COND_LABELS.get(c, c))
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
    if len(view) == 0:
        st.info("No rows match this filter. Try a different value.")
    st.dataframe(view)

    # 5. keep te result (optional)
    # Students could use it in other pages
    if st.button("Keep this view as my working data",
                 help="Use this table in the next steps. Your original file is not changed."):   # CHANGED: added help text
        # reset_index renumbers rows 0, 1, 2... after filtering/sorting
        st.session_state.working = view.reset_index(drop=True)
        st.success("Working data updated (original is untouched).")

# ============================ 3. CHECK DATA ============================
elif page == PAGES[2]:
    st.title("Check data quality")
    st.caption("Look for problems in your data. This step only reports problems. It does not change your data.")
    df = need_data()
    # This only FINDS problems. It never changes the data.
    report = ops.check_quality(df)

    # a hint about what to do next
    n_missing = int(report["missing"]["Missing count"].sum())
    n_dup = len(report["duplicates"])
    n_incons = len(report["inconsistent"])
    m1, m2, m3 = st.columns(3)
    m1.metric("Missing values", n_missing)
    m2.metric("Duplicate rows", n_dup)
    m3.metric("Inconsistent text issues", n_incons)
    if n_missing or n_dup or n_incons:
        st.info("Next: go to step 4 (Clean Data) to fix these problems.")
    else:
        st.success("Your data looks clean. You can move on to step 5 (Analyze Data).")

    st.subheader("Missing values")
    st.caption("Empty cells where a value should be.")
    if len(report["missing"]):
        st.dataframe(report["missing"])
    else:
        st.success("No missing values.")

    st.subheader("Duplicate rows")
    st.caption("Rows that appear more than once. Only the extra copies are listed.")
    if len(report["duplicates"]):
        st.warning(f"{len(report['duplicates'])} duplicate rows found.")
        st.dataframe(report["duplicates"])
    else:
        st.success("No duplicate rows.")

    st.subheader("Inconsistent text")
    st.caption("The same value written in different ways, such as 'Yes', 'yes' and 'YES '.")
    if len(report["inconsistent"]):
        st.dataframe(report["inconsistent"])
    else:
        st.success("No inconsistent text.")

# ============================ 4. CLEAN DATA ============================
elif page == PAGES[3]:
    st.title("Clean data")
    df = need_data()
    st.caption("Fixes are applied to a copy. Your original upload is never changed.")
    st.caption("Work from top to bottom. After each fix, check the preview at the bottom of the page.")

    # Show the message saved before the page reloaded
    if st.session_state.get("msg"):
        st.success(st.session_state.pop("msg"))

    # --- Duplicates ---
    st.subheader("Duplicates")
    if st.button("Remove duplicate rows", help="Keeps the first copy of each repeated row."):   # CHANGED: added help text
        st.session_state.working = ops.remove_duplicates(df)
        st.session_state.msg = "Duplicate rows removed."
        st.rerun()

    # --- Missing values ---
    st.subheader("Missing values")
    st.caption("Choose a column that has empty cells, then choose how to fix them.")
    miss_cols = [c for c in df.columns if df[c].isna().any()]
    if miss_cols:
        col = st.selectbox("Column", miss_cols)
        methods = ["Remove rows", "Fill with most common values", "Fill with custom value"]
        if pd.api.types.is_numeric_dtype(df[col]):
            methods = ["Fill with mean", "Fill with median"] + methods
        method = st.selectbox("How to fix", methods,
                              help="Mean and median are only offered for number columns.")   # CHANGED: added help text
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
    st.caption("Removes extra spaces and makes the capitalization the same in one column.")
    text_cols = list(df.select_dtypes(include=["object", "string"]).columns)
    if text_cols:
        tcol = st.selectbox("Text column", text_cols)
        case = st.selectbox("Make text", ["lower", "upper", "title"],
                            help="lower = yes, upper = YES, title = Yes")   # CHANGED: added help text
        if st.button("Standardize text"):
            st.session_state.working = ops.standardize(df, tcol, case)
            st.session_state.msg = f"Standardized '{tcol}'."
            st.rerun()

    # --- Reset / save ---
    c1, c2 = st.columns(2)
    if c1.button("Reset to original", help="Undo all fixes and go back to the file you imported."):   # CHANGED: added help text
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
    # CHANGED (Next step 6): added "Frequency table" and "Find outliers"
    kind = st.selectbox("Analysis", list(ANALYSIS_HELP))
    st.caption(ANALYSIS_HELP[kind])
    result = None
    if kind in ("Summary statistics", "Correlation"):
        chosen = st.multiselect("Number columns", num, default=num)
        if chosen:
            if kind == "Summary statistics":
                result = ops.summary_stats(df, chosen)
            else:
                if len(chosen) < 2:
                    st.warning("Pick at least 2 number columns for a correlation.")
                else:
                    # CHANGED: the first column is now called "Variable" instead of "index"
                    result = ops.correlation(df, chosen).reset_index().rename(columns={"index": "Variable"})
    elif kind == "Group comparison":   # CHANGED: was "else:", because there are now more analysis types
        if not num:
            st.warning("No number columns available.")
        else:
            g = st.selectbox("Group by", list(df.columns))
            v = st.selectbox("Compare this number", num)
            s = st.selectbox("Statistic", ["mean", "median", "sum", "count", "min", "max"])
            # Show a plain message instead of a Python error
            try:
                result = ops.group_comparison(df, g, v, s)
            except Exception:
                st.warning("Choose a different column to group by than the number you want to compare.")
    elif kind == "Frequency table":
        col = st.selectbox("Column", list(df.columns))
        result = ops.frequency_table(df, col)
    elif kind == "Find outliers":
        if not num:
            st.warning("No number columns available.")
        else:
            col = st.selectbox("Number column", num)
            outlier_rows, low, high = ops.find_outliers(df, col)
            st.caption(f"Values below {low:.2f} or above {high:.2f} count as outliers.")
            if len(outlier_rows):
                result = outlier_rows
            else:
                st.success("No outliers found in this column.")
    if result is not None:
        st.dataframe(result)
        st.session_state.last_result = result   # so it can be exported later
        st.caption("You can download this result in step 7 (Export).")
    else:
        st.session_state.last_result = None

# ============================ 6. CHARTS ============================
elif page == PAGES[5]:
    st.title("Create a chart")
    df = need_data()
    num = list(df.select_dtypes(include="number").columns)
    kind = st.selectbox("Chart type", CHART_TYPES)
    st.caption(CHART_HELP[kind])   # one line that explains the chosen chart
    # clearly show the graph options
    if kind in ("Line", "Scatter", "Histogram", "Heatmap") and not num:
        st.warning("This chart needs number columns, and this dataset has none.")
        st.stop()
    if kind == "Heatmap":
        # A heatmap uses several number columns, so there is no single X variable
        heat_cols = st.multiselect("Number columns", num, default=num)
        x = None
    else:
        # CHANGED: this is your original X selector. It now also has a "Category" label for the Pie chart
        x = st.selectbox("Variable" if kind == "Histogram" else ("Category" if kind == "Pie" else "X variable"),
                         num if kind == "Histogram" else list(df.columns))
    y = None
    if kind in ("Line", "Scatter"):
        y = st.selectbox("Y variable", num)
    elif kind in ("Bar", "Box Plot"):
        pick = st.selectbox("Y variable (optional)", ["(none)"] + num)
        y = None if pick == "(none)" else pick
    title = st.text_input("Chart title", f"{kind} chart")
    if st.button("Draw chart", type="primary"):
        if kind == "Heatmap" and len(heat_cols) < 2:
            st.warning("Pick at least 2 number columns for a heatmap.")
        else:
            if kind == "Pie" and df[x].nunique() > 8:
                st.warning("This column has more than 8 categories, so the pie chart may be hard to read.")
            try:
                # CHANGED: the heatmap only gets the number columns the student picked
                fig = make_chart(df[heat_cols] if kind == "Heatmap" else df, kind, x, y, title)
                st.pyplot(fig)
                plt.close(fig)   # Free the memory used by the chart
            except Exception as e:
                st.error(f"Could not draw this chart with those variables ({e}).")

# ============================ 7. EXPORT ============================
elif page == PAGES[6]:
    st.title("Export")

    st.caption("Download your cleaned data or your latest analysis result. Excel files open directly in Excel.")
    df = need_data()
    source = st.radio("What to export", ["Cleaned data", "Last analysis result"])
    data = df if source == "Cleaned data" else st.session_state.last_result
    if data is None:
        st.info("Run an analysis first (step 5).")
    else:
        st.caption(f"The file will have {len(data)} rows and {len(data.columns)} columns.")
        fmt = st.radio("Format", ["CSV", "Excel (.xlsx)"], horizontal=True)
        base = st.session_state.name or "export"
        # The file name says what is inside, so it is not confused with the original upload
        base = f"{base}_cleaned" if source == "Cleaned data" else f"{base}_analysis"
        # CHANGED (Next step 1): the file is now built by Data_ops.to_csv_bytes / to_excel_bytes.
        # If something is missing (for example openpyxl), a plain message is shown instead of a crash.
        # (old code: buf = io.BytesIO(); data.to_excel(buf, index=False); buf.getvalue())
        try:
            if fmt == "CSV":
                st.download_button("Download", ops.to_csv_bytes(data),
                                   f"{base}.csv", "text/csv")
            else:
                st.download_button("Download", ops.to_excel_bytes(data), f"{base}.xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except ValueError as e:
            st.error(str(e))
