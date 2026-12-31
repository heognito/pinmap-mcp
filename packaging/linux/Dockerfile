# Builds the .deb and the npm package for one CPU, with Python and all libraries inside.
# Run from the top of the repository. The files appear in dist/
#   docker build -f packaging/linux/Dockerfile --output dist .
#   docker build -f packaging/linux/Dockerfile --output dist --platform linux/arm64 .
#   docker build -f packaging/linux/Dockerfile --output dist --platform linux/arm/v7 .
# On another CPU, Docker needs QEMU (docker run --privileged --rm tonistiigi/binfmt --install arm64,arm)

# Only cffi for 32-bit ARM is compiled here, so there the packages need the glibc of this system or later
FROM python:3.14-slim-bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev libffi-dev
RUN pip install --no-cache-dir --root-user-action=ignore uv==0.14.0
WORKDIR /src
COPY . .
ARG URL=""
RUN python packaging/linux/build.py /dist --url "$URL"

FROM scratch
COPY --from=build /dist/ /
