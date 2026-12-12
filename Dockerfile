# Jok3r - BlackArch Docker image (template derived from the green CI workflow
# .github/workflows/ci.yml, which runs inside blackarchlinux/blackarch:latest)
#
# Build (from the repository root):
#   docker build -t jok3r-blackarch .
# Run:
#   docker run --rm -it jok3r-blackarch -h
#
# The [blackarch] repository is already enabled in the base image, so strap.sh is
# never downloaded or run here.
# The toolbox is NOT installed at build time by default (see INSTALL_TOOLBOX below).
#
# The legacy full-install image (docker/Dockerfile, runs install-all.sh) is kept as is.

FROM blackarchlinux/blackarch:latest

LABEL maintainer="xst3nz@gmail.com"
LABEL org.label-schema.name="webmaster-exit-1/Black-Arch-port-of-jok3r"
LABEL org.label-schema.description="Docker Image for Jok3r - Network and Web Pentest Automation Framework (BlackArch port)"
LABEL org.label-schema.usage="https://github.com/webmaster-exit-1/Black-Arch-port-of-jok3r"

# --- Same base setup as CI: refresh keyring, full upgrade, Python + git ---------
RUN pacman -Sy --noconfirm archlinux-keyring \
    && pacman -Syu --noconfirm \
    && pacman -S --noconfirm --needed \
        python python-pip git \
        rbenv ruby-build \
    && pacman -Scc --noconfirm

# --- Python requirements: prefer official Arch pacman packages where they exist --
# (same requirements.txt the CI installs). Packages only available from the AUR
# (python-colored, python-libnmap, python-selenium, python-virtualenvwrapper) are
# installed with pip, as install-dependencies.sh / CI do.
RUN pacman -S --noconfirm --needed \
        python-ansi2html python-blessed python-beautifulsoup4 python-cmd2 \
        python-colorama python-colorlog python-enlighten python-gitpython \
        python-humanfriendly python-packaging python-pillow python-prettytable \
        python-regex python-requests python-setuptools python-six \
        python-sqlalchemy python-sqlalchemy-utils python-shodan python-tld \
        python-urllib3 \
    && pip install --break-system-packages --no-cache-dir \
        colored python-libnmap selenium virtualenvwrapper \
    && pacman -Scc --noconfirm

# rbenv for Ruby tools (kept from the previous Dockerfile; initialized when used)
RUN echo 'export PATH="$HOME/.rbenv/bin:$PATH"' >> /root/.bashrc \
    && echo 'eval "$(rbenv init -)"' >> /root/.bashrc
ENV PATH="/root/.rbenv/bin:/root/.rbenv/shims:${PATH}"

WORKDIR /root/jok3r
COPY . /root/jok3r/

# Sanity check: Jok3r starts and its settings parse (same idea as CI)
RUN python3 -m py_compile jok3r.py && python3 jok3r.py toolbox --show-all > /dev/null

# --- OPTIONAL: install the full toolbox at build time -------------------------
# Off by default to keep the image small and the build fast/reliable.
# Enable with:  docker build --build-arg INSTALL_TOOLBOX=true -t jok3r-blackarch .
# or install later inside a running container:
#   python3 jok3r.py toolbox --install-all --auto
# (--auto = non-interactive mode; there is no --fast option, see "toolbox -h")
ARG INSTALL_TOOLBOX=false
RUN if [ "${INSTALL_TOOLBOX}" = "true" ]; then \
        python3 jok3r.py toolbox --install-all --auto; \
    fi

ENTRYPOINT ["python3", "jok3r.py"]
CMD ["-h"]
