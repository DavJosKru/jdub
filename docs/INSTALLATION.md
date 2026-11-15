# Installation

JDUB is a folder. There is nothing to install except what it runs on: a container runtime and Python. This page covers a laptop, which is all that exists today; virtual machines and cloud accounts arrive with milestone M7.

## What you will have at the end

`./jdub --version` prints `jdub 0.1.0` and `./jdub status` prints `state: absent` (no cluster made yet) instead of an error about the container runtime.

## What you need first

| Need | Why | Notes |
| --- | --- | --- |
| Docker Desktop, Docker Engine or Podman | JDUB's nodes are containers | Docker is the one JDUB was written against. Podman is supported by the code and has not been tried: its privileged containers and its cgroup settings may need changes. |
| 4 GB of memory for containers, 6 GB better | The platform is meant to fit in 6 GB when idle (see [Memory](MEMORY.md)); what a node really uses has not been measured on a real machine yet | A warning is printed when the runtime offers less than `JDUB_MIN_MEMORY_MB`. |
| cgroup v2 | Kubernetes 1.35 and later refuse to run on the older cgroup v1 unless they are told to | `docker info` prints `Cgroup Version: 2` when you have it, and `./jdub up` prints it too. Recent Linux and recent WSL (2.5.1 and later) are on it. On cgroup v1 JDUB tells each node to accept it and prints a warning, a way out that the Kubernetes project does not recommend and means to remove; `JDUB_CGROUP_V1=refuse` stops instead. [Troubleshooting](TROUBLESHOOTING.md) says how to move to cgroup v2. |
| Python 3.10 or newer | JDUB is Python | Standard library only. |
| A few gigabytes of free disk | The seed (the images and the k3s system images) and the cluster's data | Not measured yet. |

## Steps

**Windows.** Install Docker Desktop with the WSL 2 backend and start it. To give containers more memory, create the file `.wslconfig` in your user folder with these lines, then run `wsl --shutdown` and start Docker Desktop again:

```
[wsl2]
memory=6GB
```

Install Python 3.10 or newer, open a terminal in the JDUB folder and type `jdub.cmd --version`. The script uses the `py` launcher when there is one and `python` otherwise.

**macOS.** Install Docker Desktop and start it. Give it memory in Settings, Resources (at least 4 GB). Python 3 comes with the developer tools or from python.org. In the JDUB folder type `./jdub --version`. If the system says the file is not allowed to run, type `chmod +x jdub` once.

**Linux.** Install Docker Engine (or Podman), start it, and make sure your user may talk to it (for Docker, membership of the `docker` group). Python 3.10 or newer is on most current systems. In the JDUB folder type `./jdub --version`.

Check the whole chain with:

```
./jdub --version
./jdub status
```

`status` asks the container runtime about itself, so it is the quickest way to find out whether Docker is running. Then go on with [Start here](GETTING_STARTED.md).

## Taking JDUB away again

`./jdub destroy --purge --yes` removes the cluster and everything JDUB made for it. Then delete the JDUB folder and the folder `.jdub` in your home folder (it holds the cluster's keys, its kubeconfig and the seed). The seed's images stay in your container runtime until you remove them there; `./jdub seed status` lists their names.

## If it does not work

The first line of the failure says what is wrong. `docker is not installed (or not on the PATH)` and `docker does not answer` mean the runtime is missing or not started. See [Troubleshooting](TROUBLESHOOTING.md).
