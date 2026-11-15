#!/bin/sh
# Removes everything aws/provision.sh created: the machine (its volume goes with it), the security
# group, the key pair and the SSH alias. Runs on the local machine. Copy the results and the
# archives back before running it: the volume is deleted.
#
#     aws/teardown.sh
set -eu
region=${TCC_AWS_REGION:-us-east-2}
name=tcc-c18-coverage
key="$HOME/.ssh/tcc-c18-aws"
ec2() { aws --region "$region" --output text ec2 "$@"; }

instances=$(ec2 describe-instances \
    --filters "Name=tag:Name,Values=$name" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
    --query 'Reservations[].Instances[].InstanceId')
if [ -n "$instances" ]; then
    echo "terminating $instances"
    # shellcheck disable=SC2086
    ec2 terminate-instances --instance-ids $instances >/dev/null
    # shellcheck disable=SC2086
    ec2 wait instance-terminated --instance-ids $instances
fi
vpc=$(ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId')
group=$(ec2 describe-security-groups --filters "Name=group-name,Values=$name" "Name=vpc-id,Values=$vpc" \
    --query 'SecurityGroups[0].GroupId')
if [ "$group" != "None" ]; then
    # The network interface of a terminated machine can hold the group for a few seconds.
    tries=0
    until ec2 delete-security-group --group-id "$group" 2>/dev/null; do
        tries=$((tries + 1))
        if [ "$tries" -ge 30 ]; then
            echo "the security group $group could not be deleted; remove it in the console"
            break
        fi
        sleep 10
    done
fi
ec2 delete-key-pair --key-name "$name" >/dev/null 2>&1 || true
rm -f "$key" "$key.pub" "$HOME/.ssh/known_hosts.tcc-aws"
if [ -f "$HOME/.ssh/config" ]; then
    awk '/^# tcc-aws start$/ {skip = 1} !skip {print} /^# tcc-aws end$/ {skip = 0}' "$HOME/.ssh/config" > "$HOME/.ssh/config.tmp"
    mv "$HOME/.ssh/config.tmp" "$HOME/.ssh/config"
fi
left=$(ec2 describe-volumes --filters "Name=tag:Name,Values=$name" --query 'Volumes[].VolumeId')
[ -z "$left" ] || echo "volumes still present: $left"
echo "done"
