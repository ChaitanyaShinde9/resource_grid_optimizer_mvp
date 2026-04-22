import json
from django.shortcuts import render
from . import data_loader as dl

def overview(request):
    kpis     = dl.get_overview_kpis()
    energy   = dl.get_energy_trend()
    profile  = dl.get_hourly_profile()
    tariff   = dl.get_tariff_breakdown()
    return render(request, 'dashboard/overview.html', {
        'kpis': kpis,
        'energy_json':  json.dumps(energy),
        'profile_json': json.dumps(profile),
        'tariff_json':  json.dumps(tariff),
        'active': 'overview',
    })

def energy(request):
    trend    = dl.get_energy_trend()
    profile  = dl.get_hourly_profile()
    tariff   = dl.get_tariff_breakdown()
    forecast = dl.get_forecast_data()
    return render(request, 'dashboard/energy.html', {
        'trend_json':    json.dumps(trend),
        'profile_json':  json.dumps(profile),
        'tariff_json':   json.dumps(tariff),
        'forecast_json': json.dumps(forecast),
        'mape': forecast['mape'],
        'mae':  forecast['mae'],
        'active': 'energy',
    })

def water(request):
    alerts  = dl.get_leak_alerts()
    trend   = dl.get_water_trend()
    quality = dl.get_water_quality()
    return render(request, 'dashboard/water.html', {
        'alerts':       alerts,
        'critical':     sum(1 for a in alerts if a['severity']=='critical'),
        'confirmed':    sum(1 for a in alerts if a['confirmed']),
        'trend_json':   json.dumps(trend),
        'quality_json': json.dumps(quality),
        'active': 'water',
    })

def anomaly(request):
    alerts  = dl.get_anomaly_alerts()
    summary = dl.get_anomaly_summary()
    return render(request, 'dashboard/anomaly.html', {
        'alerts':       alerts,
        'critical':     sum(1 for a in alerts if a['severity']=='critical'),
        'confirmed':    sum(1 for a in alerts if a['confirmed']),
        'summary_json': json.dumps(summary),
        'active': 'anomaly',
    })
