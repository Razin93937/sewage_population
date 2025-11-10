import argparse
import sys
from pathlib import Path
from typing import List, Optional, Union

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
import rasterio as rio
from rasterstats import zonal_stats
from shapely import Polygon
from shapely.geometry import Point

# Default projection EPSG code (Pulkovo 1942 / 3-degree Gauss-Kruger CM 108E)
DEFAULT_PROJ_EPSG = 3106

# Default buffer sizes (in meters)
DEFAULT_SITE_BUFFER = 30
DEFAULT_ENDPOINT_BUFFER = 4
DEFAULT_LINE_BUFFER = 1
DEFAULT_AREA_BUFFER = 30


def plot_sewage(
    df: gpd.GeoDataFrame,
    sites: gpd.GeoDataFrame,
    output_path: Optional[str] = None,
    proj_epsg: int = DEFAULT_PROJ_EPSG,
) -> None:
    """
    Plot the sewage lines and the areas they cover with population annotations.

    Args:
        df: GeoDataFrame containing sewage line geometries
        sites: GeoDataFrame containing site locations and population data
        output_path: Optional path to save the plot. If None, displays the plot
        proj_epsg: EPSG code for the projection to use for plotting

    Returns:
        None
    """
    _, ax = plt.subplots(figsize=(15, 15))

    # Convert the sewage lines and the sites to the same projection
    df = df.to_crs(epsg=proj_epsg)
    sites["area"] = sites["area"].to_crs(epsg=proj_epsg)

    # Plot the sewage lines
    df.plot(ax=ax, color="black", alpha=0.5)

    # Annotate the sewage lines with arrows showing flow direction
    for _, row in df.iterrows():
        coords = row.geometry.coords
        if len(coords) >= 2:
            ax.annotate(
                xy=coords[-1],
                text="",
                xytext=np.array(coords[-1])
                + (np.array(coords[-2]) - np.array(coords[-1])) * 0.1,
                arrowprops=dict(arrowstyle="->", mutation_scale=6),
            )

    # Plot the areas covered by the sewage lines
    sites["area"].plot(ax=ax, cmap="tab10", alpha=0.3)

    # Plot the sites
    sites.to_crs(epsg=proj_epsg).plot(ax=ax, cmap="tab10")

    # Annotate the sites with the population
    for _, row in sites.iterrows():
        if "population" in sites.columns and not np.isnan(row["population"]):
            ax.annotate(
                xy=np.array(row.geometry.coords[0]) + np.array([30, 30]),
                text=int(row["population"]),
                color="black",
                path_effects=[pe.withStroke(linewidth=2, foreground="white")],
            )

    ax.set_title("Sewage Lines Coverage and Population Analysis")
    ax.set_xlabel("X Coordinate")
    ax.set_ylabel("Y Coordinate")

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_path, dpi=300, bbox_inches="tight")
        print(f"Plot saved to: {output_path}")
    else:
        plt.show()


def fill_area(area: Union[Polygon, any]) -> Polygon:
    """
    Convert a buffered area to a filled polygon by extracting exterior coordinates.

    Args:
        area: A geometry object with an exterior boundary

    Returns:
        A Polygon created from the exterior coordinates
    """
    area_coords = area.exterior.coords[:-1]
    return Polygon(area_coords)


def calculate_population(
    area: gpd.GeoSeries,
    pop_raster: rio.DatasetReader,
) -> float:
    """
    Calculate the total population within a given area using zonal statistics.

    Args:
        area: GeoSeries containing the area geometry
        pop_raster: Rasterio dataset reader for population density data

    Returns:
        Total population count in the area
    """
    area = area.to_crs(pop_raster.crs)
    stats = zonal_stats(
        vectors=area,
        raster=pop_raster.read(1),
        affine=pop_raster.transform,
        nodata=pop_raster.nodata,
        stats="sum",
        all_touched=True,
    )
    return stats[0]["sum"] if stats[0]["sum"] is not None else 0.0


def find_population_coverage(
    sewage_shp_path: str,
    site_points: List[Point],
    population_raster_path: str,
    proj_epsg: int = DEFAULT_PROJ_EPSG,
    site_buffer: float = DEFAULT_SITE_BUFFER,
    endpoint_buffer: float = DEFAULT_ENDPOINT_BUFFER,
    line_buffer: float = DEFAULT_LINE_BUFFER,
    area_buffer: float = DEFAULT_AREA_BUFFER,
    output_plot: Optional[str] = None,
) -> gpd.GeoDataFrame:
    """
    Find the population covered by sewage lines for each site point.

    This function:
    1. Reads sewage line data from a shapefile
    2. For each site point, identifies connected sewage lines
    3. Calculates the area covered by those sewage lines
    4. Estimates the population within that area using population raster data

    Args:
        sewage_shp_path: Path to the shapefile containing sewage line data
        site_points: List of Point objects representing site locations
        population_raster_path: Path to the population density raster file
        proj_epsg: EPSG code for the projection system to use
        site_buffer: Buffer distance around sites in meters
        endpoint_buffer: Buffer distance around line endpoints in meters
        line_buffer: Buffer distance around lines in meters
        area_buffer: Buffer distance for final area calculation in meters
        output_plot: Optional path to save the output plot

    Returns:
        GeoDataFrame containing sites with population and area information
    """
    # Read the sewage lines and the population data
    df = gpd.read_file(sewage_shp_path)
    pop = rio.open(population_raster_path)

    # Create a GeoDataFrame of the sites
    sites = gpd.GeoDataFrame(geometry=site_points, crs=df.crs)
    sites = sites.to_crs(epsg=proj_epsg)

    # Drop the 'id' column if it exists and remove any rows with NaN values
    if "id" in df.columns:
        df = df.drop("id", axis=1)
    df = df.dropna()
    df["end"] = None
    df["color"] = 0

    # Iterate over each site
    for site_idx, _ in sites.iterrows():
        site = sites["geometry"][site_idx].buffer(site_buffer)

        # Convert the sewage lines to the same projection as the sites
        proj_df = df.to_crs(epsg=proj_epsg)

        # Subtract the site buffer from the sewage lines
        proj_df["geometry"] = proj_df.difference(site)

        # Explode multipart geometries and remove empty geometries
        proj_df = proj_df.explode(index_parts=True)
        proj_df = proj_df[~proj_df.is_empty]

        # Find the end points of the sewage lines
        for i, row in proj_df.iterrows():
            coords = row["geometry"].coords
            if len(coords) == 0:
                print(f"Warning: Empty geometry at index {i}")
            else:
                proj_df.at[i, "end"] = Point(coords[-1])

        # Buffer the end points and the sewage lines
        proj_df["end"] = gpd.GeoSeries(proj_df["end"], crs=proj_df.crs).buffer(
            endpoint_buffer, resolution=2
        )
        proj_df["line_poly"] = gpd.GeoSeries(proj_df["geometry"]).buffer(
            line_buffer, resolution=1, cap_style=2
        )

        # Function to recursively find connected sewage lines
        def find_connected(i: int, clr: int) -> None:
            """
            Recursively identify and color connected sewage lines.

            Args:
                i: Index of the current line
                clr: Color/group identifier to assign
            """
            intersecting = proj_df["end"].intersects(proj_df.at[i, "line_poly"])
            for val in intersecting[intersecting].index.values:
                other_group = proj_df.at[val, "color"]
                if other_group == 0:
                    proj_df.at[val, "color"] = clr
                    find_connected(val, clr)
                else:
                    # Merge groups
                    proj_df.loc[proj_df["color"] == other_group, "color"] = clr

        # Find the sewage lines connected to the site
        within_buffer = proj_df["end"].to_crs(proj_df.crs).within(site.buffer(10))
        for val in within_buffer[within_buffer].index.values:
            find_connected(val, 1)

        # Create the area covered by the connected sewage lines
        connected_lines = proj_df[proj_df["color"] == 1]["geometry"]
        if not connected_lines.empty:
            area = connected_lines.union_all().buffer(area_buffer)
            area = fill_area(area)

            # Calculate the population in the area
            sites.loc[site_idx, "population"] = round(
                calculate_population(gpd.GeoSeries(area, crs=proj_df.crs), pop)
            )
            sites.loc[site_idx, "area"] = area
        else:
            sites.loc[site_idx, "population"] = 0
            sites.loc[site_idx, "area"] = Polygon()

    # Convert the area column to a GeoSeries
    sites["area"] = gpd.GeoSeries(sites["area"], crs=proj_df.crs)

    # Plot the results
    plot_sewage(df, sites, output_plot, proj_epsg)

    return sites


def parse_coordinates(coord_str: str) -> Point:
    """
    Parse a coordinate string into a Point object.

    Args:
        coord_str: String in format "lon,lat" or "lon lat"

    Returns:
        Point object with the parsed coordinates

    Raises:
        ValueError: If the coordinate string is invalid
    """
    try:
        # Handle both comma and space separators
        parts = coord_str.replace(",", " ").split()
        if len(parts) != 2:
            raise ValueError(f"Invalid coordinate format: {coord_str}")
        lon, lat = float(parts[0]), float(parts[1])
        return Point(lon, lat)
    except (ValueError, IndexError) as e:
        raise ValueError(f"Error parsing coordinates '{coord_str}': {e}")


def main() -> int:
    """
    Main entry point for the sewage population analysis tool.

    Returns:
        Exit code (0 for success, non-zero for errors)
    """
    parser = argparse.ArgumentParser(
        description="Analyze sewage line coverage and estimate served population",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage with a shapefile and site coordinates
  python sewage_population.py \\
    --sewage-shp "path/to/sewage_lines.shp" \\
    --population-raster "path/to/population.tif" \\
    --sites "90.406601,23.881399" "90.408233,23.880638"

  # With custom output and projection
  python sewage_population.py \\
    --sewage-shp "sewage.shp" \\
    --population-raster "pop.tif" \\
    --sites "90.406601,23.881399" \\
    --output-plot "results.png" \\
    --output-csv "results.csv" \\
    --proj-epsg 3106
        """,
    )

    parser.add_argument(
        "--sewage-shp",
        type=str,
        required=True,
        help="Path to the sewage lines shapefile",
    )

    parser.add_argument(
        "--population-raster",
        type=str,
        required=True,
        help="Path to the population density raster file (GeoTIFF)",
    )

    parser.add_argument(
        "--sites",
        type=str,
        nargs="+",
        required=True,
        help="Site coordinates as 'lon,lat' pairs (e.g., '90.406601,23.881399')",
    )

    parser.add_argument(
        "--output-plot",
        type=str,
        default=None,
        help="Path to save the output plot (PNG/PDF). If not specified, displays interactively",
    )

    parser.add_argument(
        "--output-csv",
        type=str,
        default=None,
        help="Path to save the results as CSV",
    )

    parser.add_argument(
        "--proj-epsg",
        type=int,
        default=DEFAULT_PROJ_EPSG,
        help=f"EPSG code for projection system (default: {DEFAULT_PROJ_EPSG})",
    )

    parser.add_argument(
        "--site-buffer",
        type=float,
        default=DEFAULT_SITE_BUFFER,
        help=f"Buffer distance around sites in meters (default: {DEFAULT_SITE_BUFFER})",
    )

    parser.add_argument(
        "--endpoint-buffer",
        type=float,
        default=DEFAULT_ENDPOINT_BUFFER,
        help=f"Buffer distance around line endpoints in meters (default: {DEFAULT_ENDPOINT_BUFFER})",
    )

    parser.add_argument(
        "--line-buffer",
        type=float,
        default=DEFAULT_LINE_BUFFER,
        help=f"Buffer distance around lines in meters (default: {DEFAULT_LINE_BUFFER})",
    )

    parser.add_argument(
        "--area-buffer",
        type=float,
        default=DEFAULT_AREA_BUFFER,
        help=f"Buffer distance for area calculation in meters (default: {DEFAULT_AREA_BUFFER})",
    )

    args = parser.parse_args()

    # Validate input files exist
    if not Path(args.sewage_shp).exists():
        print(f"Error: Sewage shapefile not found: {args.sewage_shp}", file=sys.stderr)
        return 1

    if not Path(args.population_raster).exists():
        print(
            f"Error: Population raster not found: {args.population_raster}",
            file=sys.stderr,
        )
        return 1

    # Parse site coordinates
    try:
        site_points = [parse_coordinates(coord) for coord in args.sites]
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    print(f"Processing {len(site_points)} site(s)...")
    print(f"Sewage shapefile: {args.sewage_shp}")
    print(f"Population raster: {args.population_raster}")

    # Run the analysis
    try:
        results = find_population_coverage(
            sewage_shp_path=args.sewage_shp,
            site_points=site_points,
            population_raster_path=args.population_raster,
            proj_epsg=args.proj_epsg,
            site_buffer=args.site_buffer,
            endpoint_buffer=args.endpoint_buffer,
            line_buffer=args.line_buffer,
            area_buffer=args.area_buffer,
            output_plot=args.output_plot,
        )

        # Display results
        print("\nResults:")
        print("=" * 60)
        for idx, row in results.iterrows():
            print(f"Site {idx + 1}: {row.geometry}")
            if "population" in results.columns:
                print(f"  Population: {int(row['population']):,}")
        print("=" * 60)

        # Save to CSV if requested
        if args.output_csv:
            Path(args.output_csv).parent.mkdir(parents=True, exist_ok=True)
            # Prepare data for CSV (exclude complex geometry)
            output_data = results.drop(columns=["area"]).copy()
            output_data["longitude"] = output_data.geometry.x
            output_data["latitude"] = output_data.geometry.y
            output_data = output_data.drop(columns=["geometry"])
            output_data.to_csv(args.output_csv, index=False)
            print(f"\nResults saved to: {args.output_csv}")

        return 0

    except Exception as e:
        print(f"Error during analysis: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
