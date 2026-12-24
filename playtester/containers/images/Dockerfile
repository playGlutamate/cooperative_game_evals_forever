# The images that games run in, one stage each: base, screen and browser. `playtester` builds them on your machine the
# first time that it needs one. Ubuntu 24.04, because Unity and Unreal support it and it lives until 2029.

FROM docker.io/library/ubuntu:24.04 AS base
LABEL playtester=image
COPY packages.sh /usr/local/sbin/playtester-packages
# The libraries that engines look for even when they draw nothing. libicu74 and libssl3 are for .NET games.
RUN --mount=type=secret,id=ca,mode=0444 playtester-packages \
    python3 ca-certificates tzdata fontconfig fonts-dejavu-core \
    libasound2t64 libfontconfig1 libfreetype6 libgcc-s1 libicu74 libssl3t64 libstdc++6 zlib1g \
    && useradd --uid 1001 --no-create-home --home-dir /home/player --shell /bin/sh player \
    && mkdir -p /home/player /game
ENV LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
WORKDIR /game

# Takes the pauses out of a game's clock, for the screen driver. Its compiler stays in this stage.
FROM base AS clock
RUN --mount=type=secret,id=ca,mode=0444 playtester-packages gcc libc6-dev
COPY clock.c /tmp/
RUN mkdir -p /usr/local/lib/playtester \
    && cc -shared -fPIC -O2 -o /usr/local/lib/playtester/clock.so /tmp/clock.c -ldl -lpthread

# A screen that nobody sees, with OpenGL and Vulkan in software, and sound that nobody hears.
FROM base AS screen
RUN --mount=type=secret,id=ca,mode=0444 playtester-packages \
    xvfb x11-xkb-utils xkb-data pulseaudio \
    libgl1 libgl1-mesa-dri libegl1 libgles2 libglu1-mesa libvulkan1 mesa-vulkan-drivers \
    libdbus-1-3 libpulse0 libturbojpeg libudev1 libwayland-client0 libwayland-cursor0 libwayland-egl1 \
    libx11-6 libx11-xcb1 libxcursor1 libxdamage1 libxext6 libxfixes3 libxi6 libxinerama1 libxkbcommon0 \
    libxrandr2 libxrender1 libxss1 libxtst6 libxxf86vm1
COPY --from=clock /usr/local/lib/playtester/ /usr/local/lib/playtester/

# Chromium without windows, for games on a web page. It draws WebGL in software.
FROM docker.io/chromedp/headless-shell:stable@sha256:4e0b5aa7371da0f37d5aec4287254ee074753ad220a25206332a11459ae2e0b0 AS chromium

# Most web games have a server or a build that wants Node.
FROM docker.io/library/node:22-bookworm-slim AS node

FROM base AS browser
RUN --mount=type=secret,id=ca,mode=0444 playtester-packages \
    libnss3 libexpat1 fonts-liberation fonts-noto-color-emoji
COPY --from=chromium --chmod=755 /headless-shell/ /opt/chromium/
COPY --chmod=755 chromium.sh /usr/local/bin/chromium
COPY --from=node /usr/local/bin/node /usr/local/bin/
COPY --from=node /usr/local/lib/node_modules/npm/ /usr/local/lib/node_modules/npm/
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
ENV PLAYTESTER_BROWSER=/usr/local/bin/chromium
