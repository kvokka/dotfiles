FROM ubuntu:26.04

ARG TZ=Asia/Bangkok
ENV TZ=${TZ}

# Over HTTP a package now and then arrives broken, and apt then installs none, here and at the bootstrap of a new
# container (entrypoint.sh). Ubuntu's image has no certificates for HTTPS, so they come first.
# hadolint ignore=DL3008 # Take package versions from the base distribution's repositories.
RUN apt-get update \
  && apt-get install -y --no-install-recommends ca-certificates \
  && sed -i 's|http://|https://|' /etc/apt/sources.list.d/ubuntu.sources \
  && apt-get update \
  && apt-get install -y --no-install-recommends \
  binutils \
  build-essential \
  software-properties-common \
  curl \
  locales \
  sudo \
  tini \
  tzdata \
  zsh \
  && add-apt-repository ppa:git-core/ppa -y \
  && ln -snf "/usr/share/zoneinfo/$TZ" /etc/localtime \
  && echo "$TZ" > /etc/timezone \
  && dpkg-reconfigure -f noninteractive tzdata \
  && echo "ubuntu ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers.d/ubuntu \
  && chmod 0440 /etc/sudoers.d/ubuntu \
  && apt-get clean \
  && rm -rf /var/lib/apt/lists/*

# The base image's ubuntu user owns the directories Docker copies into a fresh home volume.
USER 1000
WORKDIR /home/ubuntu/proj/work
RUN mkdir -p /home/ubuntu/.local/share/mise/installs

COPY entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/usr/bin/tini", "--", "/entrypoint.sh"]
