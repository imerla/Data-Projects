from __future__ import annotations
import csv
import sys

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from pathlib import Path


def corr_label(r: float) -> str:
    """Return a descriptive label for correlation strength and direction."""
    if pd.isna(r):
        return "undefined"
    a = abs(r)
    s = "very strong" if a >= 0.8 else "strong" if a >= 0.6 else "moderate" if a >= 0.4 else "weak" if a >= 0.2 else "negligible"
    return s if s == "negligible" else f"{s} {'positive' if r > 0 else 'negative'}"


def describe_skew(s: float) -> str:
    """Return a descriptive label for skewness."""
    if abs(s) < 0.5:
        return "approximately symmetric"
    return "right-skewed" if s > 0 else "left-skewed"


def make_variance_share(df: pd.DataFrame) -> float:
    """Compute the proportion of price variance explained by make (eta-squared)."""
    grand = df['price'].mean()
    ss_total = ((df['price'] - grand) ** 2).sum()
    ss_between = df.groupby('make')['price'].apply(lambda s: len(s) * (s.mean() - grand) ** 2).sum()
    return ss_between / ss_total


def fmt_p(p: float) -> str:
    """Format p-value, using <0.0001 for very small values."""
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def load_data(dataset_path: Path) -> pd.DataFrame:
    """Load and validate the car dataset."""
    numeric_columns = [
        "symboling", "normalized-losses", "wheel-base", "length", "width", "height", "curb-weight",
        "engine-size", "bore", "stroke", "compression-ratio", "horsepower", "peak-rpm",
        "city-mpg", "highway-mpg", "price"
    ]
    
    column_names = [
        "symboling", "normalized-losses", "make", "fuel-type", "aspiration", "num-of-doors",
        "body-style", "drive-wheels", "engine-location", "wheel-base", "length", "width", "height", "curb-weight",
        "engine-type", "num-of-cylinders", "engine-size", "fuel-system", "bore", "stroke", "compression-ratio",
        "horsepower", "peak-rpm", "city-mpg", "highway-mpg", "price"
    ]
    
    # Validate CSV field count
    with dataset_path.open(newline="") as f:
        bad = [(i, len(r)) for i, r in enumerate(csv.reader(f), 1) if r and len(r) != 26]
    if bad:
        raise ValueError(f"Lines without 26 fields (line, count): {bad[:5]}")
    
    df_raw = pd.read_csv(dataset_path, header=None, names=column_names, na_values=["?"], quotechar='"')
    
    # Numeric parse check
    for col in numeric_columns:
        conv = pd.to_numeric(df_raw[col], errors="coerce")
        if (conv.isna() & df_raw[col].notna()).any():
            raise ValueError(f"Non-numeric values in {col}")
        df_raw[col] = conv
    
    # Data fixes
    df_raw["make"] = df_raw["make"].replace({"peugot": "peugeot"})
    cyl_map = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "twelve": 12}
    mapped = df_raw["num-of-cylinders"].map(cyl_map)
    if (mapped.isna() & df_raw["num-of-cylinders"].notna()).any():
        raise ValueError("Unexpected value in num-of-cylinders")
    df_raw["num-of-cylinders"] = mapped
    
    print('DataFrame shape:', df_raw.shape)
    print(df_raw.head())
    df_raw.info()
    
    return df_raw


def clean_data(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Clean the data and create price-specific subset."""
    df_price = df_raw.copy()
    
    # Check for duplicate rows
    duplicate_count = df_price.duplicated().sum()
    print(f"\nDuplicate rows: {duplicate_count}")
    
    # Check for missing values
    print('\nMissing values per column:')
    missing_values = df_price.isnull().sum()
    print(missing_values[missing_values > 0])
    print(f"\nTotal missing cells: {missing_values.sum()}")
    
    # Check for invalid and suspicious values with actionable policy
    print('\nChecking for invalid values:')
    zero_negative_prices = (df_price['price'] <= 0).sum()
    negative_horsepower = (df_price['horsepower'] < 0).sum()
    negative_engine_size = (df_price['engine-size'] <= 0).sum()
    zero_negative_city_mpg = (df_price['city-mpg'] <= 0).sum()
    zero_negative_highway_mpg = (df_price['highway-mpg'] <= 0).sum()
    
    print(f"Zero or negative prices: {zero_negative_prices}")
    print(f"Negative horsepower: {negative_horsepower}")
    print(f"Negative engine size: {negative_engine_size}")
    print(f"Zero or negative MPG (city): {zero_negative_city_mpg}")
    print(f"Zero or negative MPG (highway): {zero_negative_highway_mpg}")
    
    # Policy: Exclude rows with invalid values from analysis (keep NaN rows)
    if zero_negative_prices > 0:
        print(f"WARNING: Found {zero_negative_prices} rows with zero or negative prices. Excluding from analysis.")
        df_price = df_price[~(df_price['price'] <= 0)].copy()
    if negative_horsepower > 0:
        print(f"WARNING: Found {negative_horsepower} rows with negative horsepower. Excluding from analysis.")
        df_price = df_price[~(df_price['horsepower'] < 0)].copy()
    if negative_engine_size > 0:
        print(f"WARNING: Found {negative_engine_size} rows with zero or negative engine size. Excluding from analysis.")
        df_price = df_price[~(df_price['engine-size'] <= 0)].copy()
    if zero_negative_city_mpg > 0:
        print(f"WARNING: Found {zero_negative_city_mpg} rows with zero or negative city MPG. Excluding from analysis.")
        df_price = df_price[~(df_price['city-mpg'] <= 0)].copy()
    if zero_negative_highway_mpg > 0:
        print(f"WARNING: Found {zero_negative_highway_mpg} rows with zero or negative highway MPG. Excluding from analysis.")
        df_price = df_price[~(df_price['highway-mpg'] <= 0)].copy()
    
    # Remove rows with missing prices
    rows_excluded_missing_price = int(df_raw['price'].isna().sum())
    df_price = df_price.dropna(subset=["price"]).copy()
    print(f"\nRows with missing prices removed: {rows_excluded_missing_price}")
    print(f"Rows retained for price analysis: {len(df_price)}")
    
    return df_price, rows_excluded_missing_price


def flag_suspicious(df: pd.DataFrame) -> None:
    """Flag suspicious values that deviate significantly from similar engine configurations."""
    keys = ["make", "engine-type", "engine-size"]
    checks = {
        "bore": (0.15, keys),
        "stroke": (0.15, keys),
        "width": (0.03, keys + ["wheel-base"]),
        "curb-weight": (0.20, keys),
    }
    for col, (tol, group_keys) in checks.items():
        g = df.groupby(group_keys)[col]
        dev = (df[col] - g.transform("median")).abs() / g.transform("median")
        bad = (g.transform("count") >= 4) & (dev > tol)
        if bad.any():
            print(f"Suspicious {col}:")
            print(df.loc[bad, ["make", col]])


def analyze_data(df_price: pd.DataFrame) -> dict:
    """Perform statistical analysis on the data."""
    results = {}
    
    # Descriptive statistics
    print('\n=== Descriptive Statistics ===')
    print('\nPrice Statistics:')
    print(df_price['price'].describe())
    print(f"Median price: ${df_price['price'].median():,.2f}")
    
    print('\nHorsepower Statistics:')
    print(df_price['horsepower'].describe())
    print(f"Median horsepower: {df_price['horsepower'].median():.1f}")
    
    print('\nEngine Size Statistics:')
    print(df_price['engine-size'].describe())
    print(f"Median engine size: {df_price['engine-size'].median():.1f}")
    
    print('\nCurb Weight Statistics:')
    print(df_price['curb-weight'].describe())
    print(f"Median curb weight: {df_price['curb-weight'].median():.1f}")
    
    # Skewness analysis
    print('\n=== Skewness Analysis ===')
    print(f"Price skewness: {df_price['price'].skew():.2f}")
    print(f"Horsepower skewness: {df_price['horsepower'].skew():.2f}")
    print(f"Engine size skewness: {df_price['engine-size'].skew():.2f}")
    
    # Price tertile cut points
    print('\n=== Price Tertile Cut Points ===')
    print(df_price['price'].quantile([1/3, 2/3]))
    
    # Grouping by drive-wheels and body-style
    pivot_median = df_price.pivot_table(values='price', index='drive-wheels', columns='body-style', aggfunc='median')
    pivot_count = df_price.pivot_table(values='price', index='drive-wheels', columns='body-style', aggfunc='count').fillna(0).astype(int)
    
    print('\nPivot Table (median price):')
    print(pivot_median)
    print('\nPivot Table (sample size):')
    print(pivot_count)
    
    results['pivot_median'] = pivot_median
    results['pivot_count'] = pivot_count
    
    # Correlation analysis
    print('\n=== Correlation Analysis ===')
    print('Note: Correlation does not imply causation')
    numeric_features = ['price', 'engine-size', 'horsepower', 'curb-weight', 'highway-mpg', 'city-mpg', 'wheel-base', 'num-of-cylinders']
    correlation_matrix = df_price[numeric_features].corr()
    print('\nCorrelation matrix (Pearson):')
    print(correlation_matrix.round(3))
    
    # Spearman correlation
    spearman_matrix = df_price[numeric_features].corr(method='spearman')
    print('\nCorrelation matrix (Spearman):')
    print(spearman_matrix.round(3))
    
    results['correlation_matrix'] = correlation_matrix
    results['spearman_matrix'] = spearman_matrix
    
    # Additional detailed analyses
    print('\n=== Detailed Analysis: Price by Body Style ===')
    body_style_stats = df_price.groupby('body-style')['price'].agg(['count', 'mean', 'median', 'std', 'min', 'max']).round(2)
    body_style_stats.columns = ['Count', 'Mean Price', 'Median Price', 'Std Dev', 'Min Price', 'Max Price']
    print(body_style_stats)
    results['body_style_stats'] = body_style_stats
    
    print('\n=== Analysis: Price vs Engine Size ===')
    engine_size_corr = df_price["price"].corr(df_price["engine-size"])
    print(f'Correlation between price and engine size: {engine_size_corr:.3f}')
    results['engine_size_corr'] = engine_size_corr
    
    print('\n=== Analysis: Price vs Horsepower ===')
    horsepower_corr = df_price["price"].corr(df_price["horsepower"])
    print(f'Correlation between price and horsepower: {horsepower_corr:.3f}')
    results['horsepower_corr'] = horsepower_corr
    
    print('\n=== Detailed Analysis: Price by Fuel Type ===')
    fuel_type_stats = df_price.groupby('fuel-type')['price'].agg(['count', 'mean', 'median', 'std', 'min', 'max']).round(2)
    fuel_type_stats.columns = ['Count', 'Mean Price', 'Median Price', 'Std Dev', 'Min Price', 'Max Price']
    print(fuel_type_stats)
    results['fuel_type_stats'] = fuel_type_stats
    
    print('\n=== Detailed Analysis: Price by Drive Wheels ===')
    drive_wheels_stats = df_price.groupby('drive-wheels')['price'].agg(['count', 'mean', 'median', 'std', 'min', 'max']).round(2)
    drive_wheels_stats.columns = ['Count', 'Mean Price', 'Median Price', 'Std Dev', 'Min Price', 'Max Price']
    print(drive_wheels_stats)
    results['drive_wheels_stats'] = drive_wheels_stats
    
    print('\n=== Detailed Analysis: Price by Make ===')
    make_stats = df_price.groupby('make')['price'].agg(['count', 'mean', 'median', 'std', 'min', 'max']).round(2)
    make_stats.columns = ['Count', 'Mean Price', 'Median Price', 'Std Dev', 'Min Price', 'Max Price']
    make_stats = make_stats.sort_values('Median Price', ascending=False)
    print(make_stats)
    results['make_stats'] = make_stats
    
    # Statistical tests
    print('\n=== Statistical Tests ===')
    print('Note: These tests do not control for make (brand effects).')
    
    # Kruskal-Wallis test for body style (groups with n >= 5)
    body_style_groups = [group['price'].values for name, group in df_price.groupby('body-style') if len(group) >= 5]
    kruskal_body = stats.kruskal(*body_style_groups)
    print(f'Kruskal-Wallis test for body style (groups with n >= 5): H-statistic={kruskal_body.statistic:.3f}, p-value {fmt_p(kruskal_body.pvalue)}')
    if kruskal_body.pvalue < 0.05:
        print('  Significant differences in price across body styles (p < 0.05)')
    else:
        print('  No significant differences in price across body styles')
    
    # Kruskal-Wallis test for drive wheels (groups with n >= 5)
    drive_wheels_groups = [group['price'].values for name, group in df_price.groupby('drive-wheels') if len(group) >= 5]
    kruskal_drive = stats.kruskal(*drive_wheels_groups)
    print(f'Kruskal-Wallis test for drive wheels (groups with n >= 5): H-statistic={kruskal_drive.statistic:.3f}, p-value {fmt_p(kruskal_drive.pvalue)}')
    if kruskal_drive.pvalue < 0.05:
        print('  Significant differences in price across drive wheels (p < 0.05)')
    else:
        print('  No significant differences in price across drive wheels')
    
    # Mann-Whitney U test for diesel vs gas
    diesel_prices = df_price[df_price['fuel-type'] == 'diesel']['price'].dropna()
    gas_prices = df_price[df_price['fuel-type'] == 'gas']['price'].dropna()
    if len(diesel_prices) > 0 and len(gas_prices) > 0:
        mannwhitney = stats.mannwhitneyu(diesel_prices, gas_prices, alternative='two-sided')
        print(f'Mann-Whitney U test for diesel vs gas: U-statistic={mannwhitney.statistic:.1f}, p-value {fmt_p(mannwhitney.pvalue)}')
        if mannwhitney.pvalue < 0.05:
            print('  Weak, unadjusted evidence of a price difference between diesel and gas (p < 0.05); not controlled for make')
        else:
            print('  No significant difference in price between diesel and gas')
    
    print('\n=== Analysis: Fuel Efficiency vs Price ===')
    city_mpg_corr = df_price["price"].corr(df_price["city-mpg"])
    highway_mpg_corr = df_price["price"].corr(df_price["highway-mpg"])
    print(f'Correlation between price and city MPG: {city_mpg_corr:.3f}')
    print(f'Correlation between price and highway MPG: {highway_mpg_corr:.3f}')
    results['city_mpg_corr'] = city_mpg_corr
    results['highway_mpg_corr'] = highway_mpg_corr
    
    return results


def create_visualizations(df_price: pd.DataFrame, results: dict, output_dir: Path) -> None:
    """Create all visualizations and save them to output directory."""
    
    # Price histogram
    plt.figure(figsize=(12, 8), dpi=300)
    sns.histplot(df_price['price'], kde=True, bins=30, color='steelblue')
    plt.title('Distribution of Car Prices in the Dataset', fontsize=14, fontweight='bold')
    plt.xlabel('Price (USD, nominal, ~1985)', fontsize=12)
    plt.ylabel('Number of Cars', fontsize=12)
    plt.tight_layout()
    plt.savefig(output_dir / 'histogram_price.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    print('\n=== Interpretation: Price Distribution ===')
    skew = df_price['price'].skew()
    mean_price = df_price['price'].mean()
    median_price = df_price['price'].median()
    print(f'Skewness {skew:.2f} ({describe_skew(skew)}); '
          f'mean ${mean_price:,.0f} is {"above" if mean_price > median_price else "below"} the median ${median_price:,.0f}')
    
    # Boxplot of price by body style
    body_order = df_price['body-style'].unique()
    plt.figure(figsize=(14, 8), dpi=300)
    ax = sns.boxplot(x='body-style', y='price', data=df_price, order=body_order, color='lightblue', showfliers=False)
    sns.stripplot(x='body-style', y='price', data=df_price, order=body_order, color='black', alpha=0.4, size=3)
    plt.title('Car Price Distribution by Body Style', fontsize=14, fontweight='bold')
    plt.xlabel('Body Style', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    body_counts = df_price['body-style'].value_counts()
    ax.set_xticks(range(len(body_order)))
    ax.set_xticklabels([f"{b}\n(n={body_counts[b]})" for b in body_order], rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig(output_dir / 'boxplot_price_by_bodystyle.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Boxplot of price by fuel type
    fuel_order = df_price['fuel-type'].unique()
    plt.figure(figsize=(10, 7), dpi=300)
    ax = sns.boxplot(x='fuel-type', y='price', data=df_price, order=fuel_order, color='lightblue', showfliers=False)
    sns.stripplot(x='fuel-type', y='price', data=df_price, order=fuel_order, color='black', alpha=0.4, size=3)
    plt.title('Car Price Distribution by Fuel Type', fontsize=14, fontweight='bold')
    plt.xlabel('Fuel Type', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    fuel_counts = df_price['fuel-type'].value_counts()
    ax.set_xticks(range(len(fuel_order)))
    ax.set_xticklabels([f"{f}\n(n={fuel_counts[f]})" for f in fuel_order], rotation=0, ha='center')
    plt.tight_layout()
    plt.savefig(output_dir / 'boxplot_price_by_fueltype.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    print('\n=== Interpretation: Price by Fuel Type ===')
    fuel_type_stats = results['fuel_type_stats']
    highest_fuel = fuel_type_stats['Median Price'].idxmax()
    lowest_fuel = fuel_type_stats['Median Price'].idxmin()
    print(f'{highest_fuel} has the higher median price (${fuel_type_stats.loc[highest_fuel, "Median Price"]:,.2f}, n={int(fuel_type_stats.loc[highest_fuel, "Count"])})')
    print(f'{lowest_fuel} has the lower median price (${fuel_type_stats.loc[lowest_fuel, "Median Price"]:,.2f}, n={int(fuel_type_stats.loc[lowest_fuel, "Count"])})')
    
    # Boxplot of price by drive wheels
    drive_order = df_price['drive-wheels'].unique()
    plt.figure(figsize=(10, 7), dpi=300)
    ax = sns.boxplot(x='drive-wheels', y='price', data=df_price, order=drive_order, color='lightblue', showfliers=False)
    sns.stripplot(x='drive-wheels', y='price', data=df_price, order=drive_order, color='black', alpha=0.4, size=3)
    plt.title('Car Price Distribution by Drive Wheels', fontsize=14, fontweight='bold')
    plt.xlabel('Drive Wheels', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    drive_counts = df_price['drive-wheels'].value_counts()
    ax.set_xticks(range(len(drive_order)))
    ax.set_xticklabels([f"{d}\n(n={drive_counts[d]})" for d in drive_order], rotation=0, ha='center')
    plt.tight_layout()
    plt.savefig(output_dir / 'boxplot_price_by_drivewheels.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Bar chart of median price by make
    plt.figure(figsize=(14, 8), dpi=300)
    make_median = df_price.groupby('make')['price'].median().sort_values(ascending=False)
    ax = sns.barplot(x=make_median.index, y=make_median.values, color='steelblue')
    plt.title('Median Car Price by Make', fontsize=14, fontweight='bold')
    plt.xlabel('Make', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    counts = df_price['make'].value_counts()
    ax.set_xticks(range(len(make_median)))
    ax.set_xticklabels([f"{m}\n(n={counts[m]})" for m in make_median.index], rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig(output_dir / 'barplot_median_price_by_make.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    print('\n=== Interpretation: Price by Make ===')
    make_stats = results['make_stats']
    make_ranked = make_stats[make_stats['Count'] >= 5]
    highest_make = make_ranked['Median Price'].idxmax()
    lowest_make = make_ranked['Median Price'].idxmin()
    print(f'{highest_make} has the highest median price (${make_ranked.loc[highest_make, "Median Price"]:,.2f}, n={int(make_ranked.loc[highest_make, "Count"])})')
    print(f'{lowest_make} has the lowest median price (${make_ranked.loc[lowest_make, "Median Price"]:,.2f}, n={int(make_ranked.loc[lowest_make, "Count"])}) (makes with n >= 5)')
    print(f"Between-make differences account for {make_variance_share(df_price):.0%} of the sample price variance (eta-squared; descriptive, in-sample, likely inflated by small groups).")
    
    # Heatmap of median price by drive-wheels and body-style
    plt.figure(figsize=(14, 10), dpi=300)
    mask = results['pivot_count'] < 3
    ax = sns.heatmap(results['pivot_median'], mask=mask, annot=True, fmt='.0f', cmap='YlGnBu')
    plt.title('Median Car Price (USD) by Drive-Wheels and Body-Style (cells with n < 3 hidden)', fontsize=14, fontweight='bold')
    plt.ylabel('Drive-Wheels', fontsize=12)
    plt.xlabel('Body-Style', fontsize=12)
    plt.tight_layout()
    plt.savefig(output_dir / 'heatmap_drivewheels_bodystyle.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    print('\n=== Interpretation: Median Price by Drive-Wheels and Body-Style ===')
    pivot_median = results['pivot_median'].where(results['pivot_count'] >= 3)
    max_median = pivot_median.max().max()
    max_location = pivot_median.stack().idxmax()
    print(f'Highest median price: ${max_median:,.0f} for {max_location}')
    print('Some combinations have small sample sizes (see sample size heatmap), which should be considered')
    print('when interpreting these medians.')
    
    # Heatmap of sample sizes
    plt.figure(figsize=(14, 10), dpi=300)
    ax = sns.heatmap(results['pivot_count'], annot=True, fmt='d', cmap='Blues')
    plt.title('Sample Size by Drive-Wheels and Body-Style', fontsize=14, fontweight='bold')
    plt.ylabel('Drive-Wheels', fontsize=12)
    plt.xlabel('Body-Style', fontsize=12)
    plt.tight_layout()
    plt.savefig(output_dir / 'heatmap_sample_size.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    print('\n=== Interpretation: Sample Size by Drive-Wheels and Body-Style ===')
    pivot_count = results['pivot_count']
    max_sample = pivot_count.max().max()
    max_location = pivot_count.stack().idxmax()
    print(f'Largest sample: {max_sample} observations for {max_location}')
    print('Some combinations have very few samples, making their medians less reliable.')
    
    # Correlation matrix heatmap
    plt.figure(figsize=(10, 8), dpi=300)
    ax = sns.heatmap(results['correlation_matrix'], annot=True, fmt='.2f', cmap='coolwarm', center=0,
                square=True, linewidths=1)
    plt.title('Correlation Matrix of Numeric Features', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(output_dir / 'correlation_matrix.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    print('\n=== Interpretation: Correlation Analysis ===')
    engine_size_corr = results['engine_size_corr']
    horsepower_corr = results['horsepower_corr']
    curb_weight_corr = df_price['price'].corr(df_price['curb-weight'])
    city_mpg_corr = results['city_mpg_corr']
    highway_mpg_corr = results['highway_mpg_corr']
    print(f'Price vs engine size: {engine_size_corr:.3f} ({corr_label(engine_size_corr)})')
    print(f'Price vs horsepower: {horsepower_corr:.3f} ({corr_label(horsepower_corr)})')
    print(f'Price vs curb weight: {curb_weight_corr:.3f} ({corr_label(curb_weight_corr)})')
    print(f'Price vs city MPG: {city_mpg_corr:.3f} ({corr_label(city_mpg_corr)})')
    print(f'Price vs highway MPG: {highway_mpg_corr:.3f} ({corr_label(highway_mpg_corr)})')
    print('Note: correlation does not imply causation.')
    
    # Scatter plot: price vs engine size
    plt.figure(figsize=(12, 8), dpi=300)
    ax = sns.scatterplot(x='engine-size', y='price', data=df_price, alpha=0.6, color='steelblue')
    plt.title('Car Price vs Engine Size', fontsize=14, fontweight='bold')
    plt.xlabel('Engine Size (cubic inches)', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    plt.tight_layout()
    plt.savefig(output_dir / 'scatter_price_vs_enginesize.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Scatter plot: price vs horsepower
    plt.figure(figsize=(12, 8), dpi=300)
    ax = sns.scatterplot(x='horsepower', y='price', data=df_price, alpha=0.6, color='steelblue')
    plt.title('Car Price vs Horsepower', fontsize=14, fontweight='bold')
    plt.xlabel('Horsepower (hp)', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    plt.tight_layout()
    plt.savefig(output_dir / 'scatter_price_vs_horsepower.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Scatter plot: price vs city MPG
    plt.figure(figsize=(12, 8), dpi=300)
    ax = sns.scatterplot(x='city-mpg', y='price', data=df_price, alpha=0.6, color='steelblue')
    plt.title('Car Price vs City MPG', fontsize=14, fontweight='bold')
    plt.xlabel('City MPG', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    plt.tight_layout()
    plt.savefig(output_dir / 'scatter_price_vs_citympg.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Scatter plot: price vs highway MPG
    plt.figure(figsize=(12, 8), dpi=300)
    ax = sns.scatterplot(x='highway-mpg', y='price', data=df_price, alpha=0.6, color='steelblue')
    plt.title('Car Price vs Highway MPG', fontsize=14, fontweight='bold')
    plt.xlabel('Highway MPG', fontsize=12)
    plt.ylabel('Price (USD, nominal, ~1985)', fontsize=12)
    plt.tight_layout()
    plt.savefig(output_dir / 'scatter_price_vs_highwaympg.png', dpi=300, bbox_inches='tight')
    plt.close()


def print_findings(df_price: pd.DataFrame, results: dict, rows_excluded_missing_price: int) -> None:
    """Print final findings summary."""
    print('\n' + '='*70)
    print('=== FINAL FINDINGS ===')
    print('='*70)
    print('\n1. PRICE DISTRIBUTION:')
    print(f'   - The dataset contains {len(df_price)} cars with valid price information')
    print(f'   - Median price: ${df_price["price"].median():,.2f}')
    print(f'   - Mean price: ${df_price["price"].mean():,.2f}')
    print(f'   - Price range: ${df_price["price"].min():,.2f} to ${df_price["price"].max():,.2f}')
    skew = df_price['price'].skew()
    mean_price = df_price['price'].mean()
    median_price = df_price['price'].median()
    print(f'   - Skewness {skew:.2f} ({describe_skew(skew)}); '
          f'mean ${mean_price:,.0f} is {"above" if mean_price > median_price else "below"} the median ${median_price:,.0f}')
    print(f'   - {rows_excluded_missing_price} rows were excluded due to missing prices')
    
    print('\n2. CHARACTERISTICS ASSOCIATED WITH HIGHER PRICES:')
    engine_size_corr = results['engine_size_corr']
    horsepower_corr = results['horsepower_corr']
    curb_weight_corr = df_price['price'].corr(df_price['curb-weight'])
    spearman_matrix = results['spearman_matrix']
    engine_size_spearman = spearman_matrix.loc['price', 'engine-size']
    horsepower_spearman = spearman_matrix.loc['price', 'horsepower']
    curb_weight_spearman = spearman_matrix.loc['price', 'curb-weight']
    print(f'   - Engine size: Pearson {corr_label(engine_size_corr)} ({engine_size_corr:.3f}), Spearman {corr_label(engine_size_spearman)} ({engine_size_spearman:.3f})')
    print(f'   - Horsepower: Pearson {corr_label(horsepower_corr)} ({horsepower_corr:.3f}), Spearman {corr_label(horsepower_spearman)} ({horsepower_spearman:.3f})')
    print(f'   - Curb weight: Pearson {corr_label(curb_weight_corr)} ({curb_weight_corr:.3f}), Spearman {corr_label(curb_weight_spearman)} ({curb_weight_spearman:.3f})')
    
    # Determine highest/lowest from computed stats
    body_style_stats = results['body_style_stats']
    highest_body = body_style_stats['Median Price'].idxmax()
    lowest_body = body_style_stats['Median Price'].idxmin()
    print(f'   - {highest_body} body style: Highest median price (${body_style_stats.loc[highest_body, "Median Price"]:,.2f}, n={int(body_style_stats.loc[highest_body, "Count"])})')
    
    drive_wheels_stats = results['drive_wheels_stats']
    highest_drive = drive_wheels_stats['Median Price'].idxmax()
    print(f'   - {highest_drive} drive wheels: Highest median price (${drive_wheels_stats.loc[highest_drive, "Median Price"]:,.2f}, n={int(drive_wheels_stats.loc[highest_drive, "Count"])})')
    
    print('\n3. FUEL EFFICIENCY AND DRIVE WHEELS:')
    city_mpg_corr = results['city_mpg_corr']
    highway_mpg_corr = results['highway_mpg_corr']
    print(f'   - Higher fuel efficiency (city MPG): {corr_label(city_mpg_corr)} ({city_mpg_corr:.3f})')
    print(f'   - Higher fuel efficiency (highway MPG): {corr_label(highway_mpg_corr)} ({highway_mpg_corr:.3f})')
    
    lowest_drive = drive_wheels_stats['Median Price'].idxmin()
    print(f'   - {lowest_drive} drive wheels: Lower median price (${drive_wheels_stats.loc[lowest_drive, "Median Price"]:,.2f}, n={int(drive_wheels_stats.loc[lowest_drive, "Count"])})')
    print(f'   - {lowest_body} body style: Lowest median price (${body_style_stats.loc[lowest_body, "Median Price"]:,.2f}, n={int(body_style_stats.loc[lowest_body, "Count"])})')
    
    print('\n4. UNCERTAIN FINDINGS (due to sample size or data limitations):')
    fuel_type_stats = results['fuel_type_stats']
    diesel_count = fuel_type_stats.loc['diesel', 'Count'] if 'diesel' in fuel_type_stats.index else 0
    gas_count = fuel_type_stats.loc['gas', 'Count'] if 'gas' in fuel_type_stats.index else 0
    print(f'   - Diesel vs gas price comparison: Diesel has {int(diesel_count)} observations vs {int(gas_count)} for gas')
    print('   - Some drive-wheel/body-style combinations have very few samples')
    print('   - Missing values are present in some columns (e.g., normalized-losses, bore, stroke)')
    print('   - Missing values were not imputed; correlations use pairwise-complete rows')
    
    print('\n5. DATASET LIMITATIONS:')
    print(f'   - Sample size is moderate ({len(df_price)} cars after removing {rows_excluded_missing_price} with missing prices)')
    print('   - The dataset may not represent current market conditions (data appears to be from 1980s)')
    print('   - Correlation does not imply causation - relationships may be influenced by other factors')
    print('   - Some categories have small sample sizes, making comparisons less reliable')
    print(f'   - Between-make differences account for {make_variance_share(df_price):.0%} of the sample price variance (eta-squared; descriptive, in-sample, likely inflated by small groups)')
    print('   - Correlations among engine-size, horsepower, and curb-weight:')
    corr_block = results['correlation_matrix'].loc[['engine-size', 'horsepower', 'curb-weight'], ['engine-size', 'horsepower', 'curb-weight']]
    print(corr_block.round(3).to_string())
    
    print('\n' + '='*70)
    print('Analysis complete. All visualizations saved to output directory.')
    print('='*70)


def main() -> None:
    """Main function to orchestrate the car price analysis."""
    # Set up paths
    project_dir = Path(__file__).resolve().parent
    dataset_path = project_dir / "Data" / "imports-85.data"
    output_dir = project_dir / "output"
    
    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Check if dataset exists
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")
    
    # Load data
    df_raw = load_data(dataset_path)
    
    # Clean data
    df_price, rows_excluded_missing_price = clean_data(df_raw)
    
    # Flag suspicious values
    flag_suspicious(df_price)
    
    # Analyze data
    analysis_results = analyze_data(df_price)
    
    # Create visualizations
    create_visualizations(df_price, analysis_results, output_dir)
    
    # Print findings
    print_findings(df_price, analysis_results, rows_excluded_missing_price)
    
    # Keep terminal open so user can see results (only in interactive mode)
    if sys.stdin.isatty():
        input("\nPress Enter to exit...")


if __name__ == "__main__":
    main()