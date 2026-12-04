import pandas as pd
import io   # used to build the CSV / Excel download files in memory

# store the main functions: import, filter, quality check, cleaning, and analysis
MAX_ROWS = 100_000

# Import --> FR1,FR3
def read_file(uploaded) -> pd.DataFrame:
    # uploaded --> is Streamlit's upload object
    # Ensure the uploaded file types are .csv and .xlsx
    name = uploaded.name.lower()
    # df --> data frame
    try:
        if name.endswith(".csv"):
            df = pd.read_csv(uploaded)
        elif name.endswith(".xlsx"):
            df = pd.read_excel(uploaded)
        else:
            raise ValueError("Invalid file type, try .csv or .xlsx")
    except pd.errors.EmptyDataError:
        raise ValueError("The file is empty")
    # These must stay ABOVE "except ValueError", because both errors are kinds of ValueError.
    except UnicodeDecodeError:
        # the file is not text, or not saved as UTF-8
        raise ValueError("The file could not be read. Try saving it as CSV (UTF-8) and upload it again")
    except pd.errors.ParserError:
        # a broken CSV, for example rows with different numbers of columns
        raise ValueError("The file could not be read. Check that every row has the same number of columns")
    except ImportError:
        # reading .xlsx files needs the openpyxl library
        # ask user to install to support this function
        raise ValueError("Reading Excel files needs the openpyxl library. Install it with: pip install openpyxl")
    except ValueError:
        raise
    except Exception:
        raise ValueError("The file could not be read. "
                         "Check that it is a table with a header row")

    # Check if a file only has a header row or no data.
    if df.empty:
        raise ValueError("The file is empty")

    # Check is a file too larger for this program
    if len(df) > MAX_ROWS:
        raise ValueError("The file is too large")

    return df

# Manage/filter --> FR5
def filter_data(df, column,condition, value=None, value2=None):
    # Return only the rows where values/columns match the chosen condition
    # Value2 is only used by "between" (the upper limit)
    # s --> a series
    # Condition --> the type of filter
    s = df[column]
    if condition == "equals":
        return df[s.astype(str) == str(value)]
    if condition == "contains":
        # Ignore capitalization and treat missing values with "na"
        return df[s.astype(str).str.contains(str(value),case=False,na=False)]
    if condition == ">":
        return df[s > value]
    if condition == "<":
        return df[s < value]
    if condition == "between":
        return df[s.between(value, value2)]
    if condition == "is missing":
        return df[s.isna()]
    # Unknown condition: return the data unfiltered rather than falling
    return df

# Check quality --> FR6, FR7, FR8
def check_quality(df:pd.DataFrame) -> dict:
    # return a report regarding missing counts, duplicate rows, or inconsistent text
    # will not change the data

    # Missing values --> FR6
    missing = df.isna().sum()
    missing = missing[missing > 0].rename("Missing count").reset_index()
    # convert the variable and missing count to a two-column table
    missing.columns = ["Variable", "Missing count"]

    # Duplicate rows --> FR7
    duplicates = df[df.duplicated(keep="first")]
    # keep the first copy as original N rest as duplicates

    # Inconsistent text --> FR8
    rows = [] # collect one entry per problem
    for col in df.select_dtypes(include=["object", "string"]).columns:
        s = df[col].dropna().astype(str)
        # A value differs from its cleaned version if it has leading/trailing spaces
        extra_space = int((s != s.str.strip().str.replace(r"\s+", " ", regex=True)).sum())

        # ensure all words are in lowercase
        norm = s.str.strip().str.lower()
        variants = s.groupby(norm).nunique()

        # Number of word groups that have more than one spelling
        case_groups = int((variants > 1).sum())

        # Only report issues that exist
        if extra_space:
            rows.append((col,"Extra spaces",extra_space))
        if case_groups:
            rows.append((col,"Different capitalization",case_groups))
    inconsistent = pd.DataFrame(rows,columns=["Variable","Issue type","Count"])

    # Group all three results together
    return{"missing":missing,"duplicates":duplicates,"inconsistent":inconsistent}

# Clean data and work on a copied sheet
def remove_duplicates(df):
    # Keeping the first copy of each duplicated values
    return df.drop_duplicates().reset_index(drop=True)

def handle_missing(df,column,method,custom=None):
    # Work on a copy
    df = df.copy()
    if method == "Remove rows":
        return df.dropna(subset=[column]).reset_index(drop=True)

    # Mean and median only make sense for number columns
    numeric = pd.api.types.is_numeric_dtype(df[column])
    if method == "Fill with mean" and numeric:
        df[column]=df[column].fillna(df[column].mean())
    elif method == "Fill with median" and numeric:
        df[column]=df[column].fillna(df[column].median())
    elif method == "Fill with most common values":
        # mode() returns most frequent values
        mode = df[column].mode()
        if not mode.empty:
            df[column]=df[column].fillna(mode.iloc[0])
    elif method == "Fill with custom value":
        if numeric:
             # The text box gives a string, so convert it for number columns.
            try:
                custom = float(custom)
            except (TypeError, ValueError):
                raise ValueError("Enter a number for this column.")
        df[column] = df[column].fillna(custom)
    return df

def standardize(df,column,case="lower"):
    df = df.copy()
    # handles missing values --> remove empty space
    s = df[column].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)

    # Apply the capitalization style the user picks
    if case == "lower":
        s = s.str.lower()
    elif case == "upper":
        s = s.str.upper()
    elif case == "title":
        s = s.str.title()

    # Keep empty cells as None
    df[column] = s.astype(object).where(s.notna(),None)
    return df

# Analyze data ---> FR11
def summary_stats(df,columns):
    # find count, mean, std, min, quartile, and max for each chosen column
    # describe() returns count, mean, std, min, 25%, 50%, 75% and max
    return df[columns].describe().T.reset_index().rename(columns={"index":"Variable"})

def correlation(df,columns):
    # correlation matrix between the chosen number columns (-1 to 1)
    return df[columns].corr(numeric_only=True)

def group_comparison(df, group_col,value_col,stat = "mean"):
    # compare a number column across groups (ex: Average, Max, Mean...)
    out = df.groupby(group_col)[value_col].agg(stat).reset_index()
    # Give the result columns readable name
    out.columns = [group_col,f"{stat} of {value_col}"]
    return out


# =====================================================================
# New analysis options
# =====================================================================
def frequency_table(df, column):
    # count how many times each value appears in a column, and the percent of all rows
    counts = df[column].value_counts(dropna=False)
    out = counts.rename("Count").reset_index()
    out.columns = [column, "Count"]
    out["Percent"] = (out["Count"] / len(df) * 100).round(1)
    return out

def find_outliers(df, column):
    # Find unusual values with the IQR rule (the same rule a box plot uses)
    # A value is an outlier if it is below Q1 - 1.5 x IQR or above Q3 + 1.5 x IQR
    # Returns the outlier rows plus the lower and upper limits, so the app can explain them
    q1 = df[column].quantile(0.25)
    q3 = df[column].quantile(0.75)
    iqr = q3 - q1
    low = q1 - 1.5 * iqr
    high = q3 + 1.5 * iqr
    rows = df[(df[column] < low) | (df[column] > high)]
    return rows, low, high


# =====================================================================
# Export (FR13)
# The code that builds the files used to sit inside App.py. It is now here
# so it can be tested without opening the browser.
# =====================================================================
def to_csv_bytes(df):
    # "utf-8-sig" adds a small marker at the start of the file, so Excel shows
    # accents and special characters correctly when the CSV is opened in Excel
    return df.to_csv(index=False).encode("utf-8-sig")

def to_excel_bytes(df, sheet_name="Data"):
    # Build an .xlsx file in memory and return it as bytes
    # Raises ValueError with a plain message, so the app can show it instead of crashing
    try:
        import openpyxl   # pandas needs this library to write .xlsx files
    except ImportError:
        raise ValueError("Excel export needs the openpyxl library. Install it with: pip install openpyxl")
    buf = io.BytesIO()
    try:
        # the "with" block saves the file when it ends, so getvalue() below has the full file
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name)
    except Exception as e:
        raise ValueError(f"The Excel file could not be created ({e}). Try exporting as CSV instead")
    return buf.getvalue()

