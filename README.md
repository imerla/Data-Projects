# Car Price Analysis

This project performs a comprehensive exploratory data analysis (EDA) of car prices and their relationships with various features. The analysis includes data cleaning, statistical analysis, and visualization to understand the factors that influence car prices.

This project is an exploratory and statistical analysis of historical (1985) automobile prices. It does not build a predictive model.

## Features

- Data loading and validation
- Missing value handling (no imputation)
- Descriptive statistics and skewness analysis
- Correlation analysis (Pearson and Spearman)
- Statistical testing (Kruskal-Wallis, Mann-Whitney U)
- Multiple visualization types (histograms, boxplots, scatter plots, heatmaps, bar charts)
- Analysis by body style, fuel type, drive wheels, make
- Correlation of price with engine size and horsepower
- Comprehensive findings summary with limitations

## Visualizations

The project generates the following visualizations saved in the `output` directory:

- `histogram_price.png` - Distribution of car prices
- `boxplot_price_by_bodystyle.png` - Price distribution by body style
- `boxplot_price_by_fueltype.png` - Price distribution by fuel type
- `boxplot_price_by_drivewheels.png` - Price distribution by drive wheels
- `barplot_median_price_by_make.png` - Median car price by make
- `heatmap_drivewheels_bodystyle.png` - Median car price by drive-wheels and body-style
- `heatmap_sample_size.png` - Sample size by drive-wheels and body-style
- `correlation_matrix.png` - Correlation matrix of numeric features
- `scatter_price_vs_enginesize.png` - Car price vs engine size
- `scatter_price_vs_horsepower.png` - Car price vs horsepower
- `scatter_price_vs_citympg.png` - Car price vs city MPG
- `scatter_price_vs_highwaympg.png` - Car price vs highway MPG

## Requirements

- Python 3.9 or higher
- pandas
- numpy
- matplotlib
- seaborn
- scipy

## Installation

1. Clone this repository
2. Create a virtual environment (recommended):
   ```bash
   python -m venv .venv
   ```
3. Activate the virtual environment:
   - Windows:
     ```bash
     .venv\Scripts\activate
     ```
   - Unix/MacOS:
     ```bash
     source .venv/bin/activate
     ```
4. Install required packages:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

1. Ensure the dataset file `Data/imports-85.data` is in the project directory
2. Run the analysis script:
   ```bash
   python car_price_analysis.py
   ```
3. View the generated plots in the `output` directory
4. Review the console output for statistical summaries and findings

## Dataset Description

The dataset contains 205 raw records, 201 after removing 4 with missing prices, with 26 features including:
- **Target variable**: `price` (car price in USD)
- **Key features**: engine-size, horsepower, curb-weight, city-mpg, highway-mpg, body-style, drive-wheels, fuel-type, make, etc.

The dataset appears to be from the 1980s and may not represent current market conditions.

**Data source**: Schlimmer, J. (1985). *Automobile* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5B01C. Licensed under CC BY 4.0. The data originates from the 1985 Ward's Automotive Yearbook, so prices are nominal 1985 USD.

For detailed column descriptions, see the `Data/imports-85.names` file included with this project (also available from UCI).

## Data Cleaning and Missing Value Strategy

### Missing Values
The following columns contain missing values in the dataset:
- `normalized-losses`: 41 missing values
- `num-of-doors`: 2 missing values
- `bore`: 4 missing values
- `stroke`: 4 missing values
- `horsepower`: 2 missing values
- `peak-rpm`: 2 missing values
- `price`: 4 missing values

### Handling Strategy
- **Price**: Rows with missing prices are dropped for price-based analysis (4 rows removed, 201 retained)
- **No imputation**: Missing values are not imputed to avoid biasing variance and correlations
- **Correlations**: Use pairwise-complete observations (rows with valid values for both variables)

### Data Validation
- Exact duplicates are counted and reported
- Checked for invalid values (zero/negative prices, negative horsepower, zero/negative engine size, etc.)
- Invalid values trigger exclusion from analysis with clear policy
- Converted all numeric columns explicitly to proper data types
- Validated that every line has 26 fields; all numeric columns must parse
- Make spelling fix (peugot to peugeot) and conversion of num-of-cylinders to integers
- Consistency check flags, but does not remove, values far from otherwise identical engine configs
- Flagged rows were reviewed and kept in analysis (e.g., Toyota curb-weight 3110)
- Width check uses wheel-base in grouping to avoid false positives on different body sizes

## Analysis Methodology

### Target Variable
- **Price**: Analyzed as the primary target variable
- Original values preserved (no normalization applied for EDA)
- Skewness is computed in the script

### Key Analyses Performed
1. **Descriptive statistics**: Mean, median, standard deviation, min, max for price, horsepower, engine size, curb weight
2. **Skewness analysis**: Checked for skewness in key variables to inform interpretation
3. **Correlation analysis**: Examined relationships between numeric features and price
4. **Group comparisons**: Analyzed price differences by body style, fuel type, drive wheels
5. **Scatter plots**: Visualized relationships between price and continuous variables (engine size, horsepower, MPG)

### Important Findings
- **Positive correlations**: Engine size, horsepower, and curb weight with price (exact values computed during analysis)
- **Negative correlations**: MPG values (city and highway) with price
- **Categorical patterns**: Highest and lowest median prices by body style, fuel type, drive wheels, and make are determined from the data
- **Fuel efficiency**: More expensive vehicles tend to have lower fuel efficiency
- **Statistical tests**: Kruskal-Wallis tests for group differences, Mann-Whitney U for diesel vs gas

### Limitations
- Sample size is moderate (201 cars after removing 4 with missing prices)
- Some categories have small sample sizes (e.g., diesel vehicles, certain drive-wheel/body-style combinations)
- Missing values are present in several columns (not imputed)
- Dataset appears to be from 1980s, may not reflect current market
- Correlation does not imply causation
- Group differences are descriptive; make is the main confounder (body style and drive-wheel differences are partly brand effects)

## Data Structure

The dataset includes the following features:
- symboling
- normalized-losses
- make
- fuel-type
- aspiration
- num-of-doors
- body-style
- drive-wheels
- engine-location
- wheel-base
- length
- width
- height
- curb-weight
- engine-type
- num-of-cylinders
- engine-size
- fuel-system
- bore
- stroke
- compression-ratio
- horsepower
- peak-rpm
- city-mpg
- highway-mpg
- price

## Output

The analysis generates:
1. High-resolution plots (300 DPI) saved in the `output` directory
2. Statistical summaries and analysis results printed to the console
3. Comprehensive findings section with key insights and limitations

## Project Structure

```
Car Price Analysis/
├── .gitignore
├── LICENSE
├── README.md
├── car_price_analysis.py
├── requirements.txt
├── Data/
│   ├── imports-85.data
│   ├── imports-85.names
│   ├── Index
│   └── misc
└── output/
    └── (12 PNG files)
```

## License

This project is open source and available under the MIT License. 