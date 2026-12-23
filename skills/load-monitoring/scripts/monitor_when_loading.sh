#!/usr/bin/env bash
# Keeps the load monitor up while a hosted load runs, from a copy outside any checkout.
# Each tick: no load task running -> nothing to do; a load task running -> the monitor is up for its run, and Prometheus
# reads that task's exporter (opens this Mac's address on the task's metrics group, as aws-monitor.sh did).
set -uo pipefail
[ -n "${REPO:-}" ] || { echo "the checkout the monitor is refreshed from is not given: set REPO" >&2; exit 2; }
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
stack="$HOME/.local/share/edgartools/monitoring-stack"
monitor="$stack/skills/load-monitoring/scripts/monitoring.py"
uvrun() { (cd / && uv run --no-project --python 3.12 python "$monitor" "$@"); }
cluster=edgartools-prod-warehouse; name=edgartools-prod-load; port=9108
machine=arn:aws:states:us-east-1:690839588395:stateMachine:edgartools-prod-load-run

task="$(aws ecs list-tasks --cluster "$cluster" --family "$name" --desired-status RUNNING --query 'taskArns[0]' --output text 2>/dev/null)"
[ -n "$task" ] && [ "$task" != None ] || { echo "$(date '+%F %T') no load task"; exit 0; }
label="$(aws stepfunctions list-executions --state-machine-arn "$machine" --status-filter RUNNING --query 'executions[0].name' --output text 2>/dev/null)"
[ -n "$label" ] && [ "$label" != None ] || label="load"

mac="$(curl -fsS --max-time 20 https://checkip.amazonaws.com | tr -d '[:space:]')"
[[ "$mac" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "no Mac address"; exit 2; }
group="$(aws ec2 describe-security-groups --filters "Name=group-name,Values=$name-metrics" --query 'SecurityGroups[0].GroupId' --output text)"
held="$(aws ec2 describe-security-groups --group-ids "$group" --query 'SecurityGroups[0].IpPermissions[].IpRanges[].CidrIp' --output text)"
open=""
for cidr in $held; do
  if [ "$cidr" = "$mac/32" ]; then open=yes; else aws ec2 revoke-security-group-ingress --group-id "$group" --protocol tcp --port "$port" --cidr "$cidr" >/dev/null; fi
done
[ -n "$open" ] || aws ec2 authorize-security-group-ingress --group-id "$group" --protocol tcp --port "$port" --cidr "$mac/32" >/dev/null
eni="$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].attachments[?type==`ElasticNetworkInterface`] | [0].details[?name==`networkInterfaceId`].value | [0]' --output text)"
address="$(aws ec2 describe-network-interfaces --network-interface-ids "$eni" --query 'NetworkInterfaces[0].Association.PublicIp' --output text)"

# The monitor pushes its dashboard on every `up`: take it from origin/main each tick, so a stale copy never replaces the live one.
repo="$REPO"
git -C "$repo" fetch -q origin main || echo "$(date '+%F %T') fetch failed: using the last origin/main"
fresh="$(mktemp -d)"
git -C "$repo" archive origin/main skills/load-monitoring infra/monitoring bezalel/__init__.py bezalel/config_home.py | tar -x -C "$fresh" \
  && rm -rf "$stack/skills/load-monitoring" "$stack/infra/monitoring" "$stack/bezalel" \
  && mv "$fresh/skills/load-monitoring" "$stack/skills/" && mv "$fresh/infra/monitoring" "$stack/infra/" && mv "$fresh/bezalel" "$stack/" \
  || { echo "$(date '+%F %T') could not refresh the monitor from origin/main: not pushing a stale dashboard"; rm -rf "$fresh"; exit 1; }
rm -rf "$fresh"

# Point Prometheus at the task's current address first: `up` reports a scrape target that still reads an old address as down.
uvrun target "$address:$port" || { echo "$(date '+%F %T') could not point Prometheus at $address:$port"; exit 1; }
uvrun --run "$label" up || echo "$(date '+%F %T') monitor up reported a problem (see its lines above)"
echo "$(date '+%F %T') monitor up for $label, reading the load task at $address:$port"
