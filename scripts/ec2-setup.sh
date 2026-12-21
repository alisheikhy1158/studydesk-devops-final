#!/bin/bash
# Prepares an Ubuntu 24.04 EC2 instance: Docker, Jenkins, kubectl and Minikube.
# Run once:  bash ec2-setup.sh
set -euo pipefail
K8S_VERSION=v1.37.4      # the version this project was tested with

echo "==> Swap, a safety margin on an 8 GB instance"
if [ ! -f /swapfile ]; then
    sudo fallocate -l 4G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo "/swapfile none swap sw 0 0" | sudo tee -a /etc/fstab > /dev/null
fi

echo "==> Docker, Java 21 and tools"
sudo apt-get update -y
sudo apt-get install -y fontconfig openjdk-21-jre git curl openssl python3 \
    docker.io docker-buildx docker-compose-v2
sudo systemctl enable --now docker

echo "==> Jenkins"
sudo mkdir -p /etc/apt/keyrings
sudo wget -qO /etc/apt/keyrings/jenkins-keyring.asc \
    https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key
echo "deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/" \
    | sudo tee /etc/apt/sources.list.d/jenkins.list > /dev/null
sudo apt-get update -y
sudo apt-get install -y jenkins
sudo usermod -aG docker jenkins
sudo usermod -aG docker "$USER"
sudo systemctl enable jenkins
sudo systemctl restart jenkins

echo "==> kubectl and Minikube"
TMP=$(mktemp -d); cd "$TMP"
curl -fsSLO "https://dl.k8s.io/release/$K8S_VERSION/bin/linux/amd64/kubectl"
curl -fsSLO https://github.com/kubernetes/minikube/releases/latest/download/minikube-linux-amd64
sudo install -m 0755 kubectl /usr/local/bin/kubectl
sudo install -m 0755 minikube-linux-amd64 /usr/local/bin/minikube
cd /; rm -rf "$TMP"

echo "==> Starting Minikube as the jenkins user, so the pipeline can use it"
# --ports publishes the app, Prometheus and Grafana on the EC2 address itself.
# containerd is used because Prometheus needs its per-container CPU and memory metrics.
sudo -iu jenkins minikube start --driver=docker --container-runtime=containerd \
    --kubernetes-version=$K8S_VERSION \
    --cpus=no-limit --memory="${MINIKUBE_MEMORY:-5g}" \
    --ports=30080:30080,30090:30090,30300:30300
sudo -iu jenkins minikube addons enable metrics-server

echo "==> Restarting the cluster automatically after a reboot"
sudo tee /etc/systemd/system/minikube.service > /dev/null <<'UNIT'
[Unit]
Description=Minikube for Jenkins
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
User=jenkins
Environment=HOME=/var/lib/jenkins
ExecStart=/usr/local/bin/minikube start

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable minikube.service

echo
sudo -iu jenkins kubectl get nodes
echo "Jenkins is on port 8080. Initial admin password:"
sudo cat /var/lib/jenkins/secrets/initialAdminPassword
