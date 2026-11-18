import matplotlib
matplotlib.use("Agg")   # draw without opening a separate window (needed for Streamlit)
import matplotlib.pyplot as plt
import seaborn as sns

# The chart types the user can choose from (FR12)
CHART_TYPES = ["Bar", "Line", "Histogram", "Scatter", "Box Plot"]

def make_chart(df, kind, x, y=None, title=""):
    # Build one chart and return the figure so App.py can display it
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(8, 4.5))

    if kind == "Bar":
        if y:
            # Average of y for each category in x
            data = df.groupby(x)[y].mean().reset_index()
            sns.barplot(data=data, x=x, y=y, ax=ax)
            ax.set_ylabel(f"Average {y}")
        else:
            # No y chosen --> count how many rows are in each category
            sns.countplot(data=df, x=x, ax=ax)
            ax.set_ylabel("Count")
    elif kind == "Line":
        sns.lineplot(data=df, x=x, y=y, ax=ax)
    elif kind == "Histogram":
        # Shows how often values fall in each range (kde adds a smooth curve)
        sns.histplot(data=df, x=x, kde=True, ax=ax)
        ax.set_ylabel("Frequency")
    elif kind == "Scatter":
        sns.scatterplot(data=df, x=x, y=y, ax=ax)
    elif kind == "Box Plot":
        if y:
            sns.boxplot(data=df, x=x, y=y, ax=ax)
        else:
            sns.boxplot(data=df, y=x, ax=ax)

    # Every chart needs a title and axis labels (AR2)
    ax.set_title(title or f"{kind} chart")
    ax.set_xlabel(x)
    if y and kind != "Bar":
        ax.set_ylabel(y)
    plt.xticks(rotation=45, ha="right")   # tilt labels so they do not overlap
    fig.tight_layout()
    return fig
