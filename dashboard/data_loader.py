"""
data_loader.py — reads CSVs once, caches in module scope for the MVP session.
"""
import csv, json, os
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from django.conf import settings

DATA_DIR = settings.DATA_DIR
_cache = {}

def _read(filename):
    if filename in _cache:
        return _cache[filename]
    path = DATA_DIR / filename
    with open(path, newline='') as f:
        rows = list(csv.DictReader(f))
    _cache[filename] = rows
    return rows

# ── KPI overview ─────────────────────────────────────────────────────────────
def get_overview_kpis():
    energy = _read('aggregated_energy_hourly.csv')
    leaks  = _read('water_leak_labeled.csv')
    anom   = _read('energy_anomaly_labeled.csv')
    feat   = _read('ml_features_training.csv')

    total_kwh   = sum(float(r['total_kwh']) for r in energy)
    total_solar  = sum(float(r['solar_gen_kwh']) for r in energy)
    peak_kw      = max(float(r['peak_kw']) for r in energy)
    avg_pf       = sum(float(r['avg_power_factor']) for r in energy) / len(energy)

    leak_count   = sum(1 for r in leaks if r['label_leak'] == '1')
    anom_count   = sum(1 for r in anom if r['label_anomaly'] == '1')
    total_water  = sum(float(r['total_kl_consumed']) for r in feat)
    energy_cost  = sum(float(r['energy_cost_inr']) for r in feat)

    return {
        'total_kwh': round(total_kwh, 1),
        'total_solar': round(total_solar, 1),
        'solar_pct': round(100 * total_solar / max(total_kwh, 1), 1),
        'peak_kw': round(peak_kw, 1),
        'avg_pf': round(avg_pf, 3),
        'leak_count': leak_count,
        'anom_count': anom_count,
        'total_water_kl': round(total_water, 1),
        'energy_cost_inr': round(energy_cost, 0),
        'days': 90,
    }

# ── Energy trend (last 7 days hourly → daily buckets) ────────────────────────
def get_energy_trend():
    rows = _read('aggregated_energy_hourly.csv')
    daily = defaultdict(lambda: {'kwh': 0, 'solar': 0, 'cost': 0})
    for r in rows:
        ts = r['hour_bucket'][:10]
        daily[ts]['kwh']   += float(r['total_kwh'])
        daily[ts]['solar'] += float(r['solar_gen_kwh'])
        tariff = 9.5 if r['tariff_zone'] == 'peak' else 5.25
        daily[ts]['cost']  += float(r['total_kwh']) * tariff

    sorted_days = sorted(daily.items())[-30:]  # last 30 days
    return {
        'labels': [d[0][5:] for d in sorted_days],          # MM-DD
        'kwh':    [round(d[1]['kwh'], 1) for d in sorted_days],
        'solar':  [round(d[1]['solar'], 1) for d in sorted_days],
        'cost':   [round(d[1]['cost'], 0) for d in sorted_days],
    }

# ── Hourly load profile (avg by hour of day) ─────────────────────────────────
def get_hourly_profile():
    rows = _read('ml_features_training.csv')
    by_hour = defaultdict(list)
    for r in rows:
        by_hour[int(r['hour_of_day'])].append(float(r['total_kwh']))
    return {
        'labels': list(range(24)),
        'avg_kwh': [round(sum(v)/len(v), 1) if v else 0 for v in [by_hour[h] for h in range(24)]],
    }

# ── Tariff breakdown ──────────────────────────────────────────────────────────
def get_tariff_breakdown():
    rows = _read('aggregated_energy_hourly.csv')
    zones = defaultdict(float)
    for r in rows:
        zones[r['tariff_zone']] += float(r['total_kwh'])
    return {
        'labels': list(zones.keys()),
        'values': [round(v, 1) for v in zones.values()],
    }

# ── Anomaly alerts ────────────────────────────────────────────────────────────
def get_anomaly_alerts(limit=50):
    rows = _read('anomaly_scores_test.csv')
    alerts = []
    for r in rows:
        if float(r['ensemble_score']) > 0.3 or r['true_label'] == '1':
            score = float(r['ensemble_score'])
            severity = 'critical' if score > 0.7 else 'high' if score > 0.5 else 'medium'
            alerts.append({
                'timestamp': r['timestamp'][:16].replace('T', ' '),
                'device':    r['device_id'][:12] + '...',
                'tag':       r['sub_meter_tag'],
                'kwh':       round(float(r['kwh_consumed']), 2),
                'score':     round(score, 3),
                'severity':  severity,
                'confirmed': r['true_label'] == '1',
            })
    alerts.sort(key=lambda x: x['score'], reverse=True)
    return alerts[:limit]

def get_anomaly_summary():
    rows = _read('anomaly_scores_test.csv')
    by_tag = defaultdict(lambda: {'total': 0, 'flagged': 0})
    for r in rows:
        tag = r['sub_meter_tag']
        by_tag[tag]['total'] += 1
        if float(r['ensemble_score']) > 0.43:
            by_tag[tag]['flagged'] += 1
    return {
        'labels': list(by_tag.keys()),
        'flagged': [by_tag[t]['flagged'] for t in by_tag],
        'total':   [by_tag[t]['total'] for t in by_tag],
    }

# ── Leak / Water ──────────────────────────────────────────────────────────────
def get_leak_alerts(limit=50):
    rows = _read('water_leak_labeled.csv')
    alerts = []
    for r in rows:
        if r['label_leak'] == '1' or float(r['flow_zscore']) > 2.0:
            fz = float(r['flow_zscore'])
            sev = 'critical' if fz > 3.0 else 'high' if fz > 2.5 else 'medium'
            alerts.append({
                'timestamp': r['timestamp'][:16].replace('T', ' '),
                'device':    r['device_id'][:12] + '...',
                'flow':      round(float(r['flow_rate_lpm']), 1),
                'pressure':  round(float(r['pressure_bar']), 2),
                'zscore':    round(fz, 2),
                'severity':  sev,
                'confirmed': r['label_leak'] == '1',
            })
    alerts.sort(key=lambda x: x['zscore'], reverse=True)
    return alerts[:limit]

def get_water_trend():
    rows = _read('ml_features_training.csv')
    daily = defaultdict(lambda: {'kl': 0, 'leak': 0})
    for r in rows:
        ts = r['hour_bucket'][:10]
        daily[ts]['kl']   += float(r['total_kl_consumed'])
        daily[ts]['leak'] += float(r['leakage_kl'])

    sorted_days = sorted(daily.items())[-30:]
    return {
        'labels': [d[0][5:] for d in sorted_days],
        'kl':     [round(d[1]['kl'], 3) for d in sorted_days],
        'leak':   [round(d[1]['leak'], 4) for d in sorted_days],
    }

def get_water_quality():
    rows = _read('water_leak_labeled.csv')
    sample = rows[::100]  # thin sample for chart
    return {
        'labels': [r['timestamp'][:10] for r in sample],
        'ph':     [round(float(r['ph_level']), 2) for r in sample],
        'tds':    [round(float(r['tds_ppm']), 1) for r in sample],
        'chlorine': [round(float(r['chlorine_mgl']), 3) for r in sample],
    }

# ── Forecast vs Actual ────────────────────────────────────────────────────────
def get_forecast_data():
    rows = _read('predictions_test.csv')
    return {
        'labels':    [r['timestamp'][:13].replace('T', ' ') for r in rows],
        'actual':    [round(float(r['actual_kwh']), 2) for r in rows],
        'predicted': [round(float(r['predicted_kwh']), 2) for r in rows],
        'mape': round(
            sum(float(r['pct_error']) for r in rows) / len(rows), 2
        ),
        'mae': round(
            sum(float(r['abs_error_kwh']) for r in rows) / len(rows), 2
        ),
    }
