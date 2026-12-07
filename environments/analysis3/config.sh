### config.sh MUST provide the following:
### $FULLENV
###
### Arrays used by the build system (optional, can be empty)
### rpms_to_remove
### replace_from_apps
### outside_commands_to_include
### outside_files_to_copy

### Optional config for custom deploy script
export VERSION_TO_MODIFY=27.01
export STABLE_VERSION=26.12
export UNSTABLE_VERSION=27.01

# Advertise the validated CUDA 12.9 target on the CPU-only build nodes.
# The locked FFmpeg build constrains __cuda >=12.4; "12" means CUDA 12.0.
export CONDA_OVERRIDE_CUDA=12.9

# Turn up the number of concurrent downloads mamba will run
export MAMBA_DOWNLOAD_THREADS=16

### Version settings
export ENVIRONMENT=analysis3
export FULLENV="${ENVIRONMENT}-${VERSION_TO_MODIFY}"

declare -a rpms_to_remove=( "openssh-clients" "openssh-server" "openssh" )
declare -a replace_from_apps=( "ucx/1.18.1" "openmpi/5.0.8")
declare -a outside_commands_to_include=( "pbs_tmrsh" "ssh" )
