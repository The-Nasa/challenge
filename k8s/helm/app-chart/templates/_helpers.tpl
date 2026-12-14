{{/*
Common labels for TicketWave Kubernetes resources
*/}}
{{- define "ticketwave.labels" -}}
app.kubernetes.io/part-of: ticketwave
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/*
Full container image URI for a given repository
*/}}
{{- define "ticketwave.image" -}}
{{- $root := index . 0 -}}
{{- $repo := index . 1 -}}
{{- if $root.Values.global.imageRegistry -}}
{{ printf "%s/%s:%s" $root.Values.global.imageRegistry $repo $root.Values.global.imageTag }}
{{- else -}}
{{ printf "%s:%s" $repo $root.Values.global.imageTag }}
{{- end -}}
{{- end -}}
