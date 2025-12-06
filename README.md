# Sewage Catchment Population Analysis Tool

A Python-based geospatial analysis tool for estimating the population served by sewage infrastructure. This tool processes sewage line shapefiles and population density raster data to determine the coverage area and population for each sewage collection site.

![catchment_figure](https://github.com/user-attachments/assets/3c9ea68f-8d08-4cac-9c0c-dc53dd3b937d)

## Table of Contents

- [Installation](#installation)
- [Usage](#usage)
- [Input Data Requirements](#input-data-requirements)
- [Examples](#examples)
- [API Documentation](#api-documentation)
- [Contributing](#contributing)

## Installation

### Prerequisites

- Python 3.8 or higher

### Step 1: Download the Tool

```bash
git clone https://github.com/razin93937/sewage_population.git
cd sewage_population
```

### Step 2: Setup Environment

```bash
# Create a virtual environment (optional but recommended)
python -m venv venv

# Activate the virtual environment
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Command Line Interface

The basic syntax is:

```bash
python sewage_population.py \
  --sewage-shp <path-to-sewage-shapefile> \
  --population-raster <path-to-population-raster> \
  --sites <site-coordinates>
```

### Command Line Options

| Option | Required | Description | Default |
|--------|----------|-------------|---------|
| `--sewage-shp` | Yes | Path to sewage lines shapefile | - |
| `--population-raster` | Yes | Path to population density raster (GeoTIFF) | - |
| `--sites` | Yes | Site coordinates as "lon,lat" pairs | - |
| `--output-plot` | No | Path to save output plot (PNG/PDF) | None (displays plot) |
| `--output-csv` | No | Path to save results as CSV | None |
| `--proj-epsg` | No | EPSG code for projection | 3106 |
| `--site-buffer` | No | Buffer around sites (meters) | 30 |
| `--endpoint-buffer` | No | Buffer around line endpoints (meters) | 4 |
| `--line-buffer` | No | Buffer around lines (meters) | 1 |
| `--area-buffer` | No | Buffer for area calculation (meters) | 30 |

### Examples

#### Basic Usage

Analyze population coverage for multiple sites:

```bash
python sewage_population.py \
  --sewage-shp "Dhakkhinkhan Sewage Line.shp" \
  --population-raster "bgd_ppp_2020.tif" \
  --sites "90.406601,23.881399" "90.408233,23.880638" "90.4132226,23.8833089"
```

#### Save Results

Generate analysis with saved plot and CSV output:

```bash
python sewage_population.py \
  --sewage-shp "sewage_lines.shp" \
  --population-raster "population.tif" \
  --sites "90.406601,23.881399" "90.408233,23.880638" \
  --output-plot "sewage_analysis.png" \
  --output-csv "population_results.csv"
```

#### Custom Projection and Buffers

Use a different projection system and custom buffer sizes:

```bash
python sewage_population.py \
  --sewage-shp "sewage_lines.shp" \
  --population-raster "population.tif" \
  --sites "90.406601,23.881399" \
  --proj-epsg 32646 \
  --site-buffer 50 \
  --area-buffer 40
```

### Using as a Python Module

You can also import and use the functions in your own Python scripts:

```python
from sewage_population import find_population_coverage
from shapely.geometry import Point

# Define your sites
sites = [
    Point(90.406601, 23.881399),
    Point(90.408233, 23.880638),
    Point(90.4132226, 23.8833089),
]

# Run the analysis
results = find_population_coverage(
    sewage_shp_path="path/to/sewage_lines.shp",
    site_points=sites,
    population_raster_path="path/to/population.tif",
    output_plot="results.png"
)

# Access results
print(results[['population']])
```

## Input Data Requirements

### Sewage Lines Shapefile

- **Format**: ESRI Shapefile (.shp)
- **Geometry Type**: LineString or MultiLineString
- **Coordinate System**: Any valid CRS (will be reprojected internally)

### Population Raster

- **Format**: GeoTIFF (.tif)
- **Data Type**: Numeric (population counts or density)
- **Coordinate System**: Any valid CRS (preferably matching the shapefile)
- **Resolution**: Higher resolution provides more accurate results
- **Recommended Sources**:
  - WorldPop (https://www.worldpop.org/)
  - LandScan (https://landscan.ornl.gov/)
  - GPWv4 (https://sedac.ciesin.columbia.edu/data/collection/gpw-v4)

### Site Coordinates

- **Format**: Decimal degrees (longitude, latitude)
- **Example**: `90.406601,23.881399`
- **Note**: Can be provided as space or comma-separated values

## How It Works

The tool performs the following steps:

1. **Load Data**: Reads sewage line geometries and population raster
2. **Project Data**: Converts all data to a common projection system
3. **For Each Site**:
   - Creates a buffer around the site location
   - Identifies sewage lines within the buffer
   - Traces connected sewage lines using endpoint analysis
   - Generates a coverage area from connected lines
   - Calculates population within the coverage area using zonal statistics
4. **Visualization**: Creates a map showing sewage lines, coverage areas, and population counts
5. **Export**: Saves results to CSV and/or plot files

## API Documentation

### Main Functions

#### `find_population_coverage()`

Main analysis function that processes sewage lines and calculates population coverage.

**Parameters:**
- `sewage_shp_path` (str): Path to sewage lines shapefile
- `site_points` (List[Point]): List of site location points
- `population_raster_path` (str): Path to population raster file
- `proj_epsg` (int): EPSG code for projection (default: 3106)
- `site_buffer` (float): Buffer around sites in meters (default: 30)
- `endpoint_buffer` (float): Buffer around endpoints in meters (default: 4)
- `line_buffer` (float): Buffer around lines in meters (default: 1)
- `area_buffer` (float): Buffer for area calculation in meters (default: 30)
- `output_plot` (Optional[str]): Path to save plot (default: None)

**Returns:**
- `gpd.GeoDataFrame`: Results with geometry, population, and area columns

#### `plot_sewage()`

Visualizes sewage lines and coverage areas with population annotations.

**Parameters:**
- `df` (gpd.GeoDataFrame): Sewage line geometries
- `sites` (gpd.GeoDataFrame): Site locations with population data
- `output_path` (Optional[str]): Path to save plot (default: None)
- `proj_epsg` (int): EPSG code for projection (default: 3106)

#### `calculate_population()`

Calculates total population within a given area using zonal statistics.

**Parameters:**
- `area` (gpd.GeoSeries): Area geometry
- `pop_raster` (rio.DatasetReader): Population raster dataset

**Returns:**
- `float`: Total population count

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/improvement`)
3. Make your changes
4. Commit your changes (`git commit -am 'Add new feature'`)
5. Push to the branch (`git push origin feature/improvement`)
6. Create a Pull Request

## Citation

If you use this tool in your research, please cite:

```
Sewage Catchment Population Analysis Tool
https://github.com/razin93937/sewage_population
```

## Contact

For questions, issues, or suggestions:
- Open an issue on GitHub
- Contact: [razin93937@gmail.com]

---

**Note**: This tool is for research and planning purposes. Population estimates are approximate and depend on the quality of input data.
