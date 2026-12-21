// StudyDesk CI/CD pipeline
// Plugins: Git, GitHub, Pipeline, Docker Pipeline, JUnit, HTML Publisher
// Credential: "dockerhub" (Username with password; use a DockerHub access token)
//
// A failing stage stops the pipeline, so every later stage runs only when the
// build, the unit tests and the functional tests before it have passed.

def SERVICES = ['auth', 'tasks', 'web']

pipeline {
    agent any

    triggers { githubPush() }        // started by the GitHub webhook

    parameters {
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '30',
               description: 'How long the application stays up before cleanup')
        booleanParam(name: 'KEEP_RUNNING', defaultValue: false,
               description: 'Skip the cleanup stage, for demonstrations')
        booleanParam(name: 'RUN_LOAD_TEST', defaultValue: false,
               description: 'Compare performance before and after scaling (about 8 minutes)')
    }

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 4, unit: 'HOURS')
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        IMAGE_TAG = "${BUILD_NUMBER}"
        WEB_PORT  = '8088'
    }

    stages {

        stage('Code Fetch') {
            steps {
                script { env.SOURCE_BRANCH = checkout(scm).GIT_BRANCH }
                sh '''
                    rm -rf reports results && mkdir -p reports/functional results
                    echo "Repository : $(git config --get remote.origin.url)"
                    echo "Branch     : ${SOURCE_BRANCH#origin/}"
                    echo "Commit     : $(git log -1 --format='%h by %an: %s')"
                    echo "Checkout status:"
                    git status
                '''
            }
        }

        stage('Code Build') {
            steps {
                script {
                    SERVICES.each { svc ->
                        // A clean Python container is the build agent for each service
                        docker.image('python:3.12-slim').inside("-e HOME=${WORKSPACE}") {
                            dir("services/${svc}") {
                                sh '''
                                    python -m venv --clear .venv
                                    . .venv/bin/activate
                                    pip install --quiet --no-cache-dir -r requirements-dev.txt flake8
                                    pip check
                                    flake8 --config ../../.flake8 .
                                    python -m compileall -q *.py
                                    python -c "import app; print(app.app.url_map)"
                                '''
                            }
                        }
                    }
                }
            }
        }

        stage('Unit Tests') {
            steps {
                script {
                    SERVICES.each { svc ->
                        docker.image('python:3.12-slim').inside("-e HOME=${WORKSPACE}") {
                            dir("services/${svc}") {
                                sh """
                                    . .venv/bin/activate
                                    pytest -v -p no:cacheprovider -o junit_suite_name=${svc} \
                                        --junitxml=${WORKSPACE}/reports/unit-${svc}.xml
                                """
                            }
                        }
                    }
                }
            }
            post {
                always { junit 'reports/unit-*.xml' }
            }
        }

        stage('Docker Images') {
            steps {
                script {
                    withCredentials([usernamePassword(credentialsId: 'dockerhub',
                            usernameVariable: 'HUB_USER', passwordVariable: 'HUB_TOKEN')]) {
                        env.IMAGE_PREFIX = env.HUB_USER
                    }
                    docker.withRegistry('', 'dockerhub') {
                        SERVICES.each { svc ->
                            def image = docker.build("${env.IMAGE_PREFIX}/studydesk-${svc}:${IMAGE_TAG}",
                                                     "--build-arg APP_VERSION=${IMAGE_TAG} services/${svc}")
                            image.push()
                            image.push('latest')
                        }
                    }
                }
            }
        }

        stage('Functional Tests') {
            steps {
                // The images built above, plus a temporary database, on a private network
                sh '''
                    docker compose --profile test build selenium
                    docker compose up -d --wait --no-build
                    docker compose --profile test run --rm --user "$(id -u):$(id -g)" selenium
                '''
            }
            post {
                always {
                    sh 'docker compose logs --no-color > reports/compose.log 2>&1 || true'
                    sh 'docker compose --profile test down --volumes --remove-orphans || true'
                    junit allowEmptyResults: true, testResults: 'reports/functional/functional.xml'
                    publishHTML(target: [reportName: 'Functional Test Report',
                        reportDir: 'reports/functional', reportFiles: 'functional.html',
                        keepAll: true, alwaysLinkToLastBuild: true, allowMissing: true])
                    archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
                }
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                sh 'minikube status'
                sh 'scripts/deploy.sh "$IMAGE_PREFIX" "$IMAGE_TAG"'
                sh 'scripts/verify.sh'
                sh 'scripts/demo-fault-tolerance.sh'
            }
        }

        stage('Prometheus and Grafana') {
            steps {
                sh 'scripts/deploy-monitoring.sh'
            }
        }

        stage('Performance Evaluation') {
            when { expression { params.RUN_LOAD_TEST } }
            steps {
                sh 'scripts/compare-scaling.sh'
            }
            post {
                always { archiveArtifacts artifacts: 'results/**', allowEmptyArchive: true }
            }
        }

        stage('Cleanup') {
            when { expression { !params.KEEP_RUNNING } }
            steps {
                echo "Application and dashboards stay up for ${params.CLEANUP_DELAY_MINUTES} minutes."
                sleep time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES'
                sh 'scripts/cleanup.sh'
            }
        }
    }

    post {
        success { echo "Build ${IMAGE_TAG} passed every stage." }
        failure { echo "Build ${IMAGE_TAG} failed. The stages after the failed one did not run." }
    }
}
