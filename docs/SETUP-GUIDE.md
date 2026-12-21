# StudyDesk setup guide

Follow the steps in order. **[S1]**, **[S2]** and so on mark screenshots for the report;
the report has a matching box for each one.

Replace `<EC2-IP>`, `<github-user>` and `<hub-user>` with your own values.

## 1. Accounts

1. **GitHub**: create an empty public repository named `studydesk-devops-final` (no README).
2. **DockerHub**: Account settings > Personal access tokens > generate a token with
   *Read & Write* permission. Keep it for step 5. Never put it in a file or in Git.

## 2. Push the code

In PowerShell, inside the `studydesk` folder:

    git init -b main
    git add .
    git add --chmod=+x scripts/*.sh
    git commit -m "StudyDesk microservices and pipeline"
    git remote add origin https://github.com/<github-user>/studydesk-devops-final.git
    git push -u origin main

The `--chmod=+x` line matters: Windows does not store the "executable" flag, and
without it Jenkins stops with *Permission denied*.

**[S1]** The repository page on GitHub.

## 3. EC2 instance

Launch an instance with:

| Setting | Value |
|---|---|
| AMI | Ubuntu Server 24.04 LTS |
| Type | `m7i-flex.large` (2 vCPU, 8 GB, offered on the free plan) or anything larger. 4 GB is not enough |
| Storage | 40 GiB gp3 |
| Key pair | your existing key |

Security group, inbound:

| Port | Source | For |
|---|---|---|
| 22 | My IP | SSH |
| 8080 | Anywhere | Jenkins, must be reachable by GitHub for the webhook |
| 30080 | My IP | StudyDesk |
| 30090 | My IP | Prometheus |
| 30300 | My IP | Grafana |

Then allocate an **Elastic IP** and associate it, so the address survives a stop/start.
On the free plan the instance uses up your credits; otherwise it is billed by the hour. Stop the instance whenever you are not
using it, and terminate it and release the Elastic IP after grading.

**[S2]** The running instance with its type. **[S3]** The security group rules.

## 4. Install everything

    ssh -i <your-key>.pem ubuntu@<EC2-IP>
    git clone https://github.com/<github-user>/studydesk-devops-final.git
    bash studydesk-devops-final/scripts/ec2-setup.sh

It ends by printing the node (status `Ready`) and the Jenkins admin password.

**[S4]** The end of the script output. Hide the password.

## 5. Jenkins

1. Open `http://<EC2-IP>:8080`, paste the password, choose **Install suggested plugins**,
   create your admin user with a strong password.
2. Manage Jenkins > Plugins > Available: install **Docker Pipeline**, **HTML Publisher**
   and, if missing, **GitHub**. Tick *Restart Jenkins*. **[S5]** Installed plugins.
3. Manage Jenkins > Credentials > System > Global > Add: *Username with password*.
   Username `<hub-user>`, password = the access token, **ID `dockerhub`**.
   **[S6]** The credentials list.
4. New Item > name `studydesk` > **Pipeline**. Tick *GitHub hook trigger for GITScm polling*.
   Definition: *Pipeline script from SCM*, Git, your repository URL, branch `*/main`,
   script path `Jenkinsfile`. Save. **[S7]** The job configuration.

## 6. Webhook

GitHub repository > Settings > Webhooks > Add webhook:

- Payload URL `http://<EC2-IP>:8080/github-webhook/` (the final slash is required)
- Content type `application/json`, event *Just the push event*

**[S8]** The webhook with a green tick.

## 7. First run

Press **Build Now** once. Jenkins has to read the `Jenkinsfile` once before it knows
about the webhook trigger and the parameters. Expect a long first run while images download.

**The application is removed 30 minutes after a successful run.** For the demonstrations,
let this build finish or abort it during the Cleanup stage, then use
**Build with Parameters** with `KEEP_RUNNING` ticked.

Take these from the `KEEP_RUNNING` build:

- **[S9]** Stage view, all stages green
- **[S10]** Console: repository, branch and checkout status
- **[S11]** Unit test results page
- **[S12]** DockerHub, the three repositories with their tags
- **[S13]** Functional Test Report page
- **[S14]** Console: deployment result with pods, services, HPA, PVC and PV
- **[S15]** StudyDesk in the browser, `http://<EC2-IP>:30080`, with a few tasks

Jenkins' security policy blocks the styling and scripts of the Functional Test Report, so it can
wrongly say that tests are still running. Download `functional.html` from the build's artifacts and
open the downloaded file instead.

## 8. Demonstrations

On the server, switch to the Jenkins user, who owns the cluster:

    sudo -iu jenkins
    cd ~/workspace/studydesk

| Run | Shows | Screenshot |
|---|---|---|
| `kubectl -n studydesk get all,hpa,pvc` | Everything deployed | **[S16]** |
| `scripts/demo-persistence.sh` | Data survives losing the MySQL pod | **[S17]** |
| `scripts/demo-fault-tolerance.sh` | A killed pod is replaced, app stays up | **[S18]** |
| `scripts/demo-autoscaling.sh` | Replicas follow the load (about 8 min) | **[S19]** |
| `scripts/compare-scaling.sh` | Performance before and after scaling (about 8 min) | **[S20]** |

**Rolling update.** Edit something visible, such as the `My tasks` heading in
`services/web/templates/index.html`. (`tests/functional/test_studydesk.py` checks that
heading, so change it there too.) Commit and push. The webhook starts a build by itself:
**[S21]** the build page showing *Started by GitHub push*. That build replaces the running
version without downtime. Then run the same switch with availability measured, going back to the
previous build's tag and forward again:

    scripts/demo-rolling-update.sh <previous-build-number>
    scripts/demo-rolling-update.sh <latest-build-number>

**[S22]** The output with the version change and the availability line.

A webhook build uses the default parameters, so it cleans up 30 minutes after it finishes.
Run these commands inside that window, or abort the build during its Cleanup stage.

**A failure stopping the pipeline.** Break a test on purpose (for example, change the
expected heading in `tests/functional/test_studydesk.py`), push, and wait for the red build.
**[S23]** The failed stage with later stages skipped, and the failure screenshot in the
report. Then undo the change and push again.

## 9. Monitoring

Grafana: `http://<EC2-IP>:30300`, user `admin`. Password:

    kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.password}' | base64 -d; echo

The StudyDesk dashboard is the home page. Take these **during or right after** the load demos:

- **[S24]** Prometheus, `http://<EC2-IP>:30090/targets`, all targets UP
- **[S25]** Grafana > Connections > Data sources
- **[S26]** Dashboard, top half (CPU, memory, replicas)
- **[S27]** Dashboard, bottom half (throughput, response time, restarts)

## 10. Cleanup

Run **Build with Parameters** with `CLEANUP_DELAY_MINUTES` = `2` and `KEEP_RUNNING` off.

**[S28]** The Cleanup stage output with nothing of StudyDesk left.

Save `results/` before this if you need the numbers: they are in
`/var/lib/jenkins/workspace/studydesk/results`, and each new build empties that folder.

## If something goes wrong

| Symptom | Fix |
|---|---|
| `Permission denied` on a script | `git add --chmod=+x scripts/*.sh`, commit, push |
| `permission denied ... docker.sock` in Jenkins | `sudo systemctl restart jenkins` |
| `minikube status` fails after a reboot | `sudo systemctl restart minikube` and wait 2 minutes |
| HPA shows `<unknown>` | Wait 2 minutes; then `minikube addons enable metrics-server` as jenkins |
| Pods stay `Pending` | Not enough CPU or memory: check `kubectl describe node minikube`, or use a larger instance |
| `ImagePullBackOff` | Check that the DockerHub repositories are public |
| Webhook shows a red cross | Port 8080 must be open to Anywhere and the URL must end in `/` |
| MySQL `Access denied` after deleting the namespace by hand | Run `scripts/cleanup.sh`, then build again |
