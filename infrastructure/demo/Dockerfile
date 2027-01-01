# Native Kagi base and CPython build use the same Debian Bookworm libc.
ARG KAGI_RUNTIME
FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c AS python-build
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends build-essential ca-certificates curl gnupg xz-utils pkg-config libssl-dev zlib1g-dev libffi-dev libbz2-dev liblzma-dev libexpat1-dev \
    && rm -rf /var/lib/apt/lists/*
COPY python-wheels.lock /tmp/python-wheels.lock
RUN set -eu; \
    cd /tmp; \
    curl -fLsS --proto '=https' https://www.python.org/ftp/python/3.13.18/Python-3.13.18.tar.xz -o Python.tar.xz; \
    curl -fLsS --proto '=https' https://www.python.org/ftp/python/3.13.18/Python-3.13.18.tar.xz.asc -o Python.tar.xz.asc; \
    echo 'abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68  Python.tar.xz' | sha256sum -c -; \
    export GNUPGHOME="$(mktemp -d)"; chmod 0700 "$GNUPGHOME"; \
    curl -fLsS --proto '=https' https://github.com/Yhg1s.gpg -o python-release-key.asc; \
    gpg --batch --import python-release-key.asc; \
    test "$(gpg --batch --with-colons --list-keys | awk -F: '$1=="fpr"{print $10; exit}')" = 7169605F62C751356D054A26A821E680E5FA6305; \
    gpg --batch --status-fd 1 --verify Python.tar.xz.asc Python.tar.xz > signature.status; \
    grep '^\[GNUPG:\] VALIDSIG ' signature.status; \
    tar -xJf Python.tar.xz; cd Python-3.13.18; \
    printf '%s\n' '*disabled*' '_sqlite3' > Modules/Setup.local; \
    ./configure --prefix=/opt/visitor-python --with-system-expat --with-ensurepip=install --disable-test-modules; \
    make -j"$(nproc)"; make install; \
    /opt/visitor-python/bin/python3 -m pip --disable-pip-version-check --cert /etc/ssl/certs/ca-certificates.crt install --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --no-cache-dir -r /tmp/python-wheels.lock; \
    /opt/visitor-python/bin/python3 -m pip check; \
    /opt/visitor-python/bin/python3 -m pip freeze --all > /opt/visitor-python/python-package-inventory.txt; \
    /opt/visitor-python/bin/python3 -m pip uninstall -y pip; \
    rm -rf /opt/visitor-python/lib/python3.13/ensurepip; \
    cp /tmp/python-wheels.lock /tmp/signature.status /opt/visitor-python/; \
    cp LICENSE /opt/visitor-python/CPython-LICENSE; \
    printf '%s\n' 'CPython 3.13.18' 'SHA256 abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68' 'Release key 7169605F62C751356D054A26A821E680E5FA6305' > /opt/visitor-python/CPython-provenance.txt
FROM ${KAGI_RUNTIME}
USER root
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends libexpat1 zlib1g libffi8 libbz2-1.0 liblzma5 libssl3 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libexpat1)" ge 2.5.0-1+deb12u6 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' util-linux)" ge 2.38.1-5+deb12u4 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --home-dir /opt/kagi-demo --shell /usr/sbin/nologin demo \
    && mkdir -p /opt/kagi-demo /opt/visitor-demo \
    && if [ -d /demo ]; then rmdir /demo; fi \
    && ln -s /opt/kagi-demo /demo \
    && chown demo:demo /opt/kagi-demo /opt/visitor-demo && chmod 0700 /opt/kagi-demo
COPY --from=python-build /opt/visitor-python /opt/visitor-python
ENV PATH="/opt/visitor-python/bin:${PATH}" AWS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
WORKDIR /opt/visitor-demo
COPY --chown=demo:demo protocol.py broker.py runtime.py worker.py https_import.py console_view.py admin_gateway.py upstream-kagi-demo topology.json ./
USER 10001:10001
# Precompute one genuine validated CPU placement plan during image build.
# Never bake the temporary planner admission key or per-visitor keys into a layer.
RUN umask 077 && kagi-config --config topology.json --output /tmp/planner.yaml \
    --join-key-output /tmp/planner.join.key --run-mode quick30 --mc-backend cpu --no-progress \
    && kagi-cluster-host inspect-plan --plan /tmp/planner.yaml --policy default > plan.json \
    && rm -f /tmp/planner.yaml /tmp/planner.join.key
# Perl core packages have unfixed source-package CVEs in both trixie and
# bookworm. Runtime never invokes Perl, so physically purge it after all
# builds/apt operations and administrator setup. No package metadata is
# concealed. The immutable image is rebuilt, not updated in place.
USER root
RUN set -eu; \
    pkgs="$(dpkg-query -W -f='${db:Status-Status} ${source:Package} ${binary:Package}\n' | awk '$1=="installed" && ($2=="perl" || $2=="libcpan-meta-yaml-perl" || $2=="libmodule-load-perl"){print $3}')"; \
    if [ -n "$pkgs" ]; then dpkg --purge --force-remove-essential --force-depends $pkgs; fi; \
    ! command -v perl; \
    test -z "$(dpkg-query -W -f='${db:Status-Status} ${source:Package} ${binary:Package}\n' | awk '$1=="installed" && ($2=="perl" || $2=="libcpan-meta-yaml-perl" || $2=="libmodule-load-perl"){print $3}')"; \
    python3 -c 'import boto3,xml.parsers.expat; print("Runtime SDK and XML import passed", xml.parsers.expat.EXPAT_VERSION)'; \
    dpkg-query -W -f='${db:Status-Status}\t${binary:Package}\t${Version}\n' > /opt/visitor-demo/runtime-package-inventory.tsv
RUN set -eu; \
    test -z "$(dpkg-query -W -f='${db:Status-Status} ${source:Package} ${binary:Package}\n' | awk '$1=="installed" && ($2=="krb5" || $2=="sqlite3"){print $3}')"; \
    test -z "$(find /usr/lib /lib /opt/visitor-python -type f \( -name 'libkrb5*' -o -name 'libsqlite3*' -o -name 'libgssapi_krb5*' \) -print)"; \
    python3 -c 'import boto3,ssl,xml.parsers.expat,importlib.util; assert importlib.util.find_spec("_sqlite3") is None; assert importlib.util.find_spec("nis") is None; print("SDK, SSL, XML, no optional SQLite/NIS modules verified:", ssl.OPENSSL_VERSION, xml.parsers.expat.EXPAT_VERSION)'; \
    find /opt/visitor-python/bin /opt/visitor-python/lib/python3.13/lib-dynload /usr/local/bin -type f \( -name "*.so" -o -name "python3.13" -o -name "kagi-cluster-host" -o -name "kagi-config" \) | while IFS= read -r f; do result="$(ldd "$f" 2>&1)" || { echo "$f: $result"; exit 1; }; case "$result" in *"not found"*|*"libkrb5"*|*"libsqlite3"*) echo "$f: $result"; exit 1;; esac; done
COPY --chown=demo:demo sdk-smoke.py /opt/visitor-demo/sdk-smoke.py
RUN python3 /opt/visitor-demo/sdk-smoke.py
USER 10001:10001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TOKIO_WORKER_THREADS=2 RAYON_NUM_THREADS=2
ENTRYPOINT ["python3","/opt/visitor-demo/worker.py"]
