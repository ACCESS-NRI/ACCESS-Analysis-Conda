# Exercise the staged image and its generated launchers before deployment.
(
    set -e
    set +u
    validation_dir="${SCRIPT_DIR}/../environments/${CONDA_ENVIRONMENT}"
    validation_dir=$(realpath "${validation_dir}")
    export SINGULARITY_BINDPATH="${OVERLAY_BASE}:/g,${validation_dir}:${validation_dir}"
    export CONTAINER_OVERLAY_PATH_OVERRIDE=1
    export CONTAINER_OVERLAY_PATH="${BUILD_STAGE_DIR}/${FULLENV}.sqsh.tmp"
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
    export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
    export MPLCONFIGDIR="${PBS_JOBFS}/matplotlib" NUMBA_CACHE_DIR="${PBS_JOBFS}/numba-cache"
    launch_bin="${CONDA_OUTER_BASE}/${SCRIPT_SUBDIR}/${FULLENV}.d/bin"
    "${launch_bin}/python" --version
    "${launch_bin}/jupyter-lab" --version
    "${launch_bin}/launcher.sh" /bin/bash "${validation_dir}/validate.sh"
)
