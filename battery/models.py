from django.db import models

class SolarReading(models.Model):
    timestamp = models.DateTimeField(unique=True)
    solar_kw = models.FloatField()

class LoadReading(models.Model):
    timestamp = models.DateTimeField(unique=True)
    load_kw = models.FloatField()

class GridPrice(models.Model):
    timestamp = models.DateTimeField(unique=True)
    price_eur_per_kwh = models.FloatField()

class DispatchResult(models.Model):
    timestamp = models.DateTimeField(unique=True)
    solar_kw = models.FloatField()
    load_kw = models.FloatField()
    price_eur_per_kwh = models.FloatField()
    battery_kw = models.FloatField()
    soc_pct = models.FloatField()
    grid_kw = models.FloatField()
    curtailed_kw = models.FloatField()