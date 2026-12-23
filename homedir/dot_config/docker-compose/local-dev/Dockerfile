FROM ubuntu:26.04

ARG TZ=Asia/Bangkok
ENV TZ=${TZ}

# hadolint ignore=DL3008 # apt versions are pinned by the ubuntu:24.04 base, not here
# Over HTTP a package now and then arrives broken, and apt then installs none, here and at the bootstrap of a new
# container (entrypoint.sh). Ubuntu's image has no certificates for HTTPS, so they come first.
RUN apt update \
  && apt install -y --no-install-recommends ca-certificates \
  && sed -i 's|http://|https://|' /etc/apt/sources.list.d/ubuntu.sources \
  && apt update \
  && apt install -y --no-install-recommends \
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

USER ubuntu
WORKDIR /home/ubuntu/proj/work

COPY entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/usr/bin/tini", "--", "/entrypoint.sh"]
