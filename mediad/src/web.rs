//! Public HTTP endpoint for an on-demand PNG snapshot.
use std::net::SocketAddr;
use std::path::PathBuf;
use std::sync::Arc;

use anyhow::{Context, Result};
use axum::{Router, routing::get};

pub async fn serve(host: &str, port: u16, frame_socket: PathBuf) -> Result<()> {
    let address: SocketAddr = format!("{host}:{port}")
        .parse()
        .with_context(|| format!("invalid snapshot address {host}:{port}"))?;
    let listener = tokio::net::TcpListener::bind(address)
        .await
        .with_context(|| format!("could not listen on {address}"))?;
    tracing::info!(%address, "serving camera snapshots");
    axum::serve(listener, router(frame_socket))
        .await
        .context("snapshot listener stopped")
}

fn router(frame_socket: PathBuf) -> Router {
    let slots = Arc::new(tokio::sync::Semaphore::new(4));
    Router::new().route(
        "/frame",
        get(move || snapshot(frame_socket.clone(), slots.clone())),
    )
}

async fn snapshot(socket: PathBuf, slots: Arc<tokio::sync::Semaphore>) -> axum::response::Response {
    use axum::http::{StatusCode, header};
    use axum::response::IntoResponse;
    let result: Result<Vec<u8>> = async {
        let permit = slots
            .try_acquire_owned()
            .context("snapshot capacity reached")?;
        let (metadata, pixels) = crate::snapshot::fetch(&socket).await?;
        tokio::task::spawn_blocking(move || {
            // The permit belongs to the encoder, even if the HTTP client disconnects.
            let _permit = permit;
            crate::snapshot::png(metadata, pixels)
        })
        .await?
    }
    .await;
    let mut response = match result {
        Ok(png) => ([(header::CONTENT_TYPE, "image/png")], png).into_response(),
        Err(error) => {
            tracing::debug!(%error, "snapshot unavailable");
            (
                StatusCode::SERVICE_UNAVAILABLE,
                "Camera snapshot unavailable; retry when capture is running.\n",
            )
                .into_response()
        }
    };
    response
        .headers_mut()
        .insert(header::CACHE_CONTROL, "no-store".parse().unwrap());
    response
}

#[cfg(all(test, any(target_os = "linux", feature = "gstreamer")))]
mod tests {
    use super::*;
    use crate::pipeline::{Frame, Frames};
    use crate::session::Video;
    use std::time::Duration;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    use tokio::net::{TcpListener, TcpStream, UnixListener};

    async fn get(address: SocketAddr, path: &str) -> Vec<u8> {
        let mut stream = TcpStream::connect(address).await.unwrap();
        let request =
            format!("GET {path} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n");
        stream.write_all(request.as_bytes()).await.unwrap();
        let mut bytes = Vec::new();
        stream.read_to_end(&mut bytes).await.unwrap();
        bytes
    }

    #[tokio::test]
    async fn frame_endpoint_returns_an_upright_png_and_root_is_absent() {
        let socket =
            std::env::temp_dir().join(format!("mediad-{:016x}.sock", rand::random::<u64>()));
        let listener = UnixListener::bind(&socket).unwrap();
        let frames = Frames::default();
        let video = Video {
            width: 2,
            height: 1,
            rotate: 90,
            intrinsics: None,
        };
        let capture = tokio::spawn(crate::frame::serve(listener, frames.clone(), video));
        let http = TcpListener::bind(("127.0.0.1", 0)).await.unwrap();
        let address = http.local_addr().unwrap();
        let app = router(socket.clone());
        let server = tokio::spawn(async move { axum::serve(http, app).await.unwrap() });
        assert!(get(address, "/").await.starts_with(b"HTTP/1.1 404 "));
        let response = tokio::spawn(get(address, "/frame"));
        tokio::time::timeout(Duration::from_secs(3), async {
            while !frames.take_request() {
                tokio::time::sleep(Duration::from_millis(1)).await;
            }
        })
        .await
        .unwrap();
        frames.deliver(Frame {
            width: 2,
            height: 1,
            format: "UYVY",
            captured_at: std::time::SystemTime::now(),
            data: vec![128, 80, 128, 100],
        });
        let response = response.await.unwrap();
        let split = response.windows(4).position(|p| p == b"\r\n\r\n").unwrap();
        let headers = std::str::from_utf8(&response[..split])
            .unwrap()
            .to_ascii_lowercase();
        assert!(headers.starts_with("http/1.1 200 "));
        assert!(headers.contains("content-type: image/png"));
        assert!(headers.contains("cache-control: no-store"));
        let image =
            image::load_from_memory_with_format(&response[split + 4..], image::ImageFormat::Png)
                .unwrap();
        assert_eq!((image.width(), image.height()), (1, 2));
        capture.abort();
        server.abort();
        std::fs::remove_file(socket).unwrap();
    }
}
