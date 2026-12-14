# [2026-11-19] Imagen A BORDO para los SWAN (Jetson Nano, arm64): ROS 2 Humble oficial (Python 3.10) para el relevo +
# venv /opt/v14 con numpy/scipy/numba/torch(CPU) para controlador_v14 (que no usa rclpy). El código NO va en la imagen:
# se sincroniza al robot (~/v14a/theory_sim) y se monta en /ts. Construir en la laptop con QEMU (construir.sh).
FROM ros:humble-ros-base
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv python3-pip && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/v14 && /opt/v14/bin/pip install --no-cache-dir --upgrade pip \
 && /opt/v14/bin/pip install --no-cache-dir "numpy==2.2.6" "scipy==1.15.3" "numba==0.61.2" \
 && /opt/v14/bin/pip install --no-cache-dir "torch==2.5.1" \
 && /opt/v14/bin/python -c "import numpy, scipy, numba, torch; print(numpy.__version__, scipy.__version__, numba.__version__, torch.__version__)"
ENV NUMBA_CACHE_DIR=/cache/numba OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
