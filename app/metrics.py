from prometheus_client import Gauge, Counter

sensor_value = Gauge('sensor_value', 'Current sensor reading', ['sensor'])
sensor_anomalies = Counter('sensor_anomalies_total', 'Total anomalies detected', ['sensor'])
sensor_last_update = Gauge('sensor_last_update_timestamp_seconds', 'Timestamp of last sensor update', ['sensor'])