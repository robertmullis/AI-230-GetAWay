# Where alerts get sent
resource "google_monitoring_notification_channel" "email" {
  display_name = "Get-A-Way alerts"
  type         = "email"
  labels = {
    email_address = var.alert_email
  }
  depends_on = [google_project_service.monitoring]
}

# METRIC 1: availability
# Google visits /health every minute from several locations.
# /health plans a real route, so it only passes if the app actually works.
resource "google_monitoring_uptime_check_config" "health" {
  display_name = "Get-A-Way health check"
  timeout      = "10s"
  period       = "60s"

  http_check {
    path    = "/health"
    port    = 443
    use_ssl = true
  }

  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = trimprefix(google_cloud_run_v2_service.app.uri, "https://")
    }
  }

  # the page must actually say "ok", not just load
  content_matchers {
    content = "ok"
  }

  depends_on = [google_project_service.monitoring]
}

# ALERT 1: email me if the site is down
resource "google_monitoring_alert_policy" "down" {
  display_name = "Get-A-Way is DOWN"
  combiner     = "OR"

  conditions {
    display_name = "Health check failing"
    condition_threshold {
      filter = "metric.type=\"monitoring.googleapis.com/uptime_check/check_passed\" AND resource.type=\"uptime_url\" AND metric.label.check_id=\"${google_monitoring_uptime_check_config.health.uptime_check_id}\""

      # fire if fewer than half of the check locations pass for 1 minute
      comparison      = "COMPARISON_LT"
      threshold_value = 0.5
      duration        = "60s"

      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_FRACTION_TRUE" # share of checks that passed
        cross_series_reducer = "REDUCE_MEAN"         # averaged across locations
      }
    }
  }

  notification_channels = [google_monitoring_notification_channel.email.id]
}

# METRIC 2 + ALERT 2: email me if the site is slow
# Cloud Run records how long every request takes; no setup needed.
resource "google_monitoring_alert_policy" "slow" {
  display_name = "Get-A-Way is SLOW"
  combiner     = "OR"

  conditions {
    display_name = "Requests taking over 2 seconds"
    condition_threshold {
      filter = "metric.type=\"run.googleapis.com/request_latencies\" AND resource.type=\"cloud_run_revision\" AND resource.label.service_name=\"getaway\""

      # fire if the slowest 5% of requests take over 2000 ms for 5 minutes
      comparison      = "COMPARISON_GT"
      threshold_value = 2000
      duration        = "300s"

      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_PERCENTILE_95"
      }
    }
  }

  notification_channels = [google_monitoring_notification_channel.email.id]
}