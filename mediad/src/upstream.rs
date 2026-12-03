//! Per-peer connections to robot, gamepad and sensor services.

use std::collections::HashMap;
use std::io;
use std::path::{Path, PathBuf};
use std::time::Duration;

use duck_ipc_proto as proto;
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use tokio::net::UnixStream;
use tokio::sync::mpsc;

/// Long enough for a loaded board, short enough that a peer gets an answer rather than a spinner.
/// A unix socket connect either succeeds immediately or the daemon is not there.
const CONNECT_TIMEOUT: Duration = Duration::from_secs(3);

/// Cap on a single write. A blocked write means the daemon has stopped reading, which is a dead
/// peer rather than a slow one.
const WRITE_TIMEOUT: Duration = Duration::from_secs(5);

/// Where each service listens. Defaults are `proto::socket`, which is where they live so that a
/// path duplicated per client cannot drift per client.
#[derive(Debug, Clone)]
pub struct Sockets {
    pub robot: PathBuf,
    pub pad: PathBuf,
    pub tof: PathBuf,
}

impl Default for Sockets {
    fn default() -> Self {
        Self {
            robot: proto::socket::ROBOT.into(),
            pad: proto::socket::PAD.into(),
            tof: proto::socket::TOF.into(),
        }
    }
}

impl Sockets {
    fn path(&self, service: proto::Service) -> &Path {
        match service {
            proto::Service::Robot => &self.robot,
            proto::Service::Pad => &self.pad,
            proto::Service::Tof => &self.tof,
        }
    }
}

struct Conn {
    write: tokio::net::unix::OwnedWriteHalf,
}

/// One connection per (service, lane), opened on demand and kept for the session.
///
/// **Keyed on the lane as well as the service**, which is what keeps a minutes-long update from
/// silencing everything else a peer asks. Every daemon serves one connection one request at a
/// time, so calls that share a connection share a queue — [`proto::Lane`] records the two
/// orderings that a single connection per service breaks. At most four sockets per service per
/// session, and in practice two.
pub struct Pool {
    sockets: Sockets,
    conns: HashMap<(proto::Service, proto::Lane), Conn>,
    /// Every reply and notification from every service, merged. Merging is safe because JSON-RPC
    /// correlates by `id`, which is the peer's business — `mediad` forwards lines without reading
    /// them, for the same reason `btd` does not: a subscription is a stream of notifications on an
    /// open connection, and correlating replies to requests would drop all but the first.
    replies: mpsc::Sender<String>,
}

impl Pool {
    pub fn new(sockets: Sockets, replies: mpsc::Sender<String>) -> Self {
        Self {
            sockets,
            conns: HashMap::new(),
            replies,
        }
    }

    /// Send one line to `service` on `lane`'s connection, connecting first if needed.
    ///
    /// Reconnect once when a service has restarted and its old socket has closed.
    pub async fn send(
        &mut self,
        service: proto::Service,
        lane: proto::Lane,
        line: &str,
    ) -> io::Result<()> {
        let key = (service, lane);
        let mut bytes = line.as_bytes().to_vec();
        bytes.push(b'\n');

        if !self.conns.contains_key(&key) {
            let conn = self.open(service, lane).await?;
            self.conns.insert(key, conn);
        }
        match self.write(key, &bytes).await {
            Err(e) if peer_is_gone(&e) => {
                let conn = self.open(service, lane).await?;
                self.conns.insert(key, conn);
                self.write(key, &bytes).await
            }
            done => done,
        }
    }

    /// One bounded write on the connection for `key`. Any failure drops that connection, so
    /// nothing keeps writing into a dead socket. Only this lane's: the others may be perfectly
    /// alive.
    async fn write(&mut self, key: (proto::Service, proto::Lane), bytes: &[u8]) -> io::Result<()> {
        let conn = self.conns.get_mut(&key).expect("connection present");
        let write = async {
            conn.write.write_all(bytes).await?;
            conn.write.flush().await
        };
        match tokio::time::timeout(WRITE_TIMEOUT, write).await {
            Ok(Ok(())) => Ok(()),
            Ok(Err(e)) => {
                self.conns.remove(&key);
                Err(e)
            }
            Err(_) => {
                self.conns.remove(&key);
                Err(io::Error::new(
                    io::ErrorKind::TimedOut,
                    "upstream write timed out",
                ))
            }
        }
    }

    async fn open(&self, service: proto::Service, lane: proto::Lane) -> io::Result<Conn> {
        let path = self.sockets.path(service);
        let stream = tokio::time::timeout(CONNECT_TIMEOUT, UnixStream::connect(path))
            .await
            .map_err(|_| io::Error::new(io::ErrorKind::TimedOut, "connect timed out"))??;

        let (read, write) = stream.into_split();
        let replies = self.replies.clone();
        let label = format!("{service:?}/{lane:?}");

        // Pumped for the session's lifetime. Responses and notifications are the same thing here:
        // a line to forward. That is what makes a subscription's stream work with no special case.
        tokio::spawn(async move {
            let mut lines = BufReader::new(read).lines();
            loop {
                match lines.next_line().await {
                    Ok(Some(line)) => {
                        // A full queue means the peer cannot keep up. Give up on the line rather
                        // than the session: telemetry is advisory, and blocking here would stall
                        // every other service too.
                        if replies.try_send(line).is_err() {
                            tracing::debug!(upstream = %label, "dropped a line; peer is behind");
                        }
                    }
                    Ok(None) => break,
                    Err(e) => {
                        tracing::debug!(upstream = %label, error = %e, "upstream read failed");
                        break;
                    }
                }
            }
            tracing::debug!(upstream = %label, "upstream closed");
        });

        tracing::debug!(service = ?service, lane = ?lane, path = %path.display(), "connected");
        Ok(Conn { write })
    }
}

/// Whether a write failed because the peer went away, rather than being slow or refusing. Only
/// these are worth one more try, because only these mean the bytes went to a daemon that is no
/// longer there. A timeout is a daemon that is there and stuck, and that is not retried.
fn peer_is_gone(e: &io::Error) -> bool {
    matches!(
        e.kind(),
        io::ErrorKind::BrokenPipe
            | io::ErrorKind::ConnectionReset
            | io::ErrorKind::ConnectionAborted
            | io::ErrorKind::NotConnected
    )
}
