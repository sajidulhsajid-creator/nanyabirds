#!/usr/bin/env python3
"""
Nanya Bird Station - Multi-Node Detection Web Interface
Displays triangulation logs and node positions on a cartesian plane
"""

import csv
import json
import os
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, jsonify, send_from_directory

app = Flask(__name__)

# Configuration - adjust these paths if needed
BIRDNET_DIR = Path.home() / "BirdNET-Pi"
RESULTS_DIR = BIRDNET_DIR / "triangulation_results"
RESULTS_CSV = RESULTS_DIR / "triangulated_positions.csv"
PLOTS_DIR = RESULTS_DIR / "plots"
DETECTIONS_CSV = BIRDNET_DIR / "triangulation_detections.csv"
LOG_FILE = BIRDNET_DIR / "triangulation.log"

# Node configuration (should match triangulation.py)
NODE_POSITIONS = {
    'A': {'x': 0.0, 'y': 0.0},
    'B': {'x': 30.0, 'y': 30.0},
    'C': {'x': 0.0, 'y': 30.0}
}


def load_results():
    """Load triangulation results from CSV"""
    results = []
    try:
        if RESULTS_CSV.exists():
            with open(RESULTS_CSV, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    results.append(row)
    except Exception as e:
        print(f"Error loading results: {e}")
    return results


def load_recent_detections(limit=100):
    """Load recent raw detections from all nodes"""
    detections = []
    try:
        if DETECTIONS_CSV.exists():
            with open(DETECTIONS_CSV, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    detections.append(row)
            # Return most recent
            detections = detections[-limit:]
    except Exception as e:
        print(f"Error loading detections: {e}")
    return detections


def get_csv_stats():
    """Get stats about the raw detections CSV"""
    stats = {
        'total': 0,
        'by_node': {'A': 0, 'B': 0, 'C': 0},
        'by_source': {'local': 0, 'LoRa': 0},
        'last_update': None
    }
    try:
        if DETECTIONS_CSV.exists():
            stats['last_update'] = datetime.fromtimestamp(
                DETECTIONS_CSV.stat().st_mtime
            ).isoformat()
            
            with open(DETECTIONS_CSV, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    stats['total'] += 1
                    node = row.get('node_id', '')
                    if node in stats['by_node']:
                        stats['by_node'][node] += 1
                    source = row.get('source', '')
                    if source in stats['by_source']:
                        stats['by_source'][source] += 1
    except Exception as e:
        print(f"Error getting CSV stats: {e}")
    return stats


def get_species_stats():
    """Get detection statistics by species"""
    results = load_results()
    stats = {}
    for r in results:
        species = r.get('species_common', 'Unknown')
        if species not in stats:
            stats[species] = {
                'count': 0,
                'avg_confidence': 0,
                'total_confidence': 0,
                'nodes': set()
            }
        stats[species]['count'] += 1
        conf = float(r.get('avg_detection_confidence', 0))
        stats[species]['total_confidence'] += conf
        nodes = r.get('nodes_used', '').split(',')
        stats[species]['nodes'].update(nodes)
    
    # Calculate averages and convert sets to lists
    for species in stats:
        if stats[species]['count'] > 0:
            stats[species]['avg_confidence'] = round(
                stats[species]['total_confidence'] / stats[species]['count'], 3
            )
        stats[species]['nodes'] = list(stats[species]['nodes'])
        del stats[species]['total_confidence']
    
    return stats


@app.route('/')
def index():
    """Main dashboard"""
    return render_template('index.html', nodes=NODE_POSITIONS)


@app.route('/api/results')
def api_results():
    """API endpoint for triangulation results"""
    results = load_results()
    return jsonify(results)


@app.route('/api/detections')
def api_detections():
    """API endpoint for recent raw detections from all nodes"""
    detections = load_recent_detections(100)
    return jsonify(detections)


@app.route('/api/detections/stats')
def api_detections_stats():
    """API endpoint for raw detection statistics"""
    stats = get_csv_stats()
    return jsonify(stats)


@app.route('/api/stats')
def api_stats():
    """API endpoint for species statistics"""
    stats = get_species_stats()
    return jsonify(stats)


@app.route('/api/nodes')
def api_nodes():
    """API endpoint for node positions"""
    return jsonify(NODE_POSITIONS)


@app.route('/api/log')
def api_log():
    """API endpoint for triangulation log (last 100 lines)"""
    lines = []
    try:
        if LOG_FILE.exists():
            with open(LOG_FILE, 'r') as f:
                all_lines = f.readlines()
                lines = all_lines[-100:]  # Last 100 lines
    except Exception as e:
        lines = [f"Error reading log: {e}"]
    return jsonify({'lines': lines})


@app.route('/api/detections/live')
def api_detections_live():
    """API endpoint for live detections CSV (last 50 lines)"""
    lines = []
    try:
        if DETECTIONS_CSV.exists():
            with open(DETECTIONS_CSV, 'r') as f:
                all_lines = f.readlines()
                # First line is header
                header = all_lines[0].strip() if all_lines else ''
                # Last 50 data lines
                data_lines = all_lines[-50:] if len(all_lines) > 50 else all_lines[1:]
                lines = [header] + [l.strip() for l in data_lines]
    except Exception as e:
        lines = [f"Error reading detections: {e}"]
    return jsonify({'lines': lines})


@app.route('/plots/<filename>')
def serve_plot(filename):
    """Serve plot images"""
    return send_from_directory(PLOTS_DIR, filename)


@app.route('/static/logo.png')
def serve_logo():
    """Serve logo - placeholder or custom"""
    logo_path = Path(__file__).parent / 'static' / 'logo.png'
    if logo_path.exists():
        return send_from_directory(logo_path.parent, 'logo.png')
    else:
        # Return a 1x1 transparent pixel as placeholder
        from flask import Response
        return Response(status=204)


if __name__ == '__main__':
    # Run on all interfaces so it's accessible from the network
    app.run(host='0.0.0.0', port=5000, debug=True)
