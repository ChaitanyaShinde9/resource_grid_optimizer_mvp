from django.urls import path
from . import views
urlpatterns = [
    path('',         views.overview, name='overview'),
    path('energy/',  views.energy,   name='energy'),
    path('water/',   views.water,    name='water'),
    path('anomaly/', views.anomaly,  name='anomaly'),
]
