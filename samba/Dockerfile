# SMB サーバー: Debian 13 の samba パッケージ
FROM debian:13

RUN apt-get update && apt-get install -y --no-install-recommends samba samba-common-bin \
    && rm -rf /var/lib/apt/lists/*

# 環境の利用者と同じ番号（1000）の利用者。SMB 共有から書き込んだファイルの所有者をこれにそろえる
RUN groupadd -g 1000 node && useradd -u 1000 -g 1000 -M -s /usr/sbin/nologin node

COPY smb.conf /etc/samba/smb.conf
COPY entrypoint.sh /usr/local/bin/applab-samba-entrypoint
RUN chmod 0755 /usr/local/bin/applab-samba-entrypoint

EXPOSE 445
ENTRYPOINT ["/usr/local/bin/applab-samba-entrypoint"]
