#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <time.h>

#include "vl53l8cx_api.h"

enum { CHUNK_BYTES = 62, ZONES = 64 };
typedef int (*Transfer)(uint16_t reg, uint8_t *data, uint32_t length, int read);

static Transfer router_transfer;
static VL53L8CX_Configuration sensor;
static VL53L8CX_ResultsData result;

static uint8_t transfer_blocks(uint16_t reg, uint8_t *data, uint32_t size, int read)
{
    while (size > 0) {
        uint32_t length = size > CHUNK_BYTES ? CHUNK_BYTES : size;
        if (router_transfer(reg, data, length, read)) {
            return VL53L8CX_STATUS_ERROR;
        }
        reg += length;
        data += length;
        size -= length;
    }
    return VL53L8CX_STATUS_OK;
}

uint8_t RdMulti(VL53L8CX_Platform *platform, uint16_t reg, uint8_t *data, uint32_t size)
{
    (void)platform;
    return transfer_blocks(reg, data, size, 1);
}

uint8_t WrMulti(VL53L8CX_Platform *platform, uint16_t reg, uint8_t *data, uint32_t size)
{
    (void)platform;
    return transfer_blocks(reg, data, size, 0);
}

uint8_t RdByte(VL53L8CX_Platform *platform, uint16_t reg, uint8_t *value)
{
    return RdMulti(platform, reg, value, 1);
}

uint8_t WrByte(VL53L8CX_Platform *platform, uint16_t reg, uint8_t value)
{
    return WrMulti(platform, reg, &value, 1);
}

void SwapBuffer(uint8_t *buffer, uint16_t size)
{
    for (uint16_t offset = 0; offset + 3 < size; offset += 4) {
        uint8_t first = buffer[offset], second = buffer[offset + 1];
        buffer[offset] = buffer[offset + 3];
        buffer[offset + 1] = buffer[offset + 2];
        buffer[offset + 2] = second;
        buffer[offset + 3] = first;
    }
}

uint8_t WaitMs(VL53L8CX_Platform *platform, uint32_t ms)
{
    (void)platform;
    struct timespec delay = { .tv_sec = ms / 1000, .tv_nsec = (long)(ms % 1000) * 1000000L };
    while (nanosleep(&delay, &delay) == -1 && errno == EINTR) {}
    return VL53L8CX_STATUS_OK;
}

int vl8_router_bind(Transfer transfer)
{
    router_transfer = transfer;
    memset(&sensor, 0, sizeof(sensor));
    sensor.platform.address = VL53L8CX_DEFAULT_I2C_ADDRESS;
    return 0;
}

int vl8_router_probe(void)
{
    uint8_t ids[2] = {0};
    if (WrByte(&sensor.platform, 0x7fff, 0)) {
        return -1;
    }
    uint8_t status = RdMulti(&sensor.platform, 0, ids, sizeof(ids));
    /* Only select the normal SDK page on a recognized multizone device. */
    if (!status && ids[0] == 0xf0 && (ids[1] == 0x0c || ids[1] == 0x02)) {
        status = WrByte(&sensor.platform, 0x7fff, 2);
    }
    return status ? -1 : (ids[0] << 8) | ids[1];
}

int vl8_router_start(uint8_t hz)
{
    int status = vl53l8cx_init(&sensor);
    if (!status) status = vl53l8cx_set_resolution(&sensor, VL53L8CX_RESOLUTION_8X8);
    if (!status) status = vl53l8cx_set_ranging_frequency_hz(&sensor, hz);
    if (!status) status = vl53l8cx_start_ranging(&sensor);
    return status;
}

int vl8_router_stop(void)
{
    return vl53l8cx_stop_ranging(&sensor);
}

int vl8_router_frame(int16_t *distance, uint8_t *status)
{
    uint8_t ready = 0;
    if (vl53l8cx_check_data_ready(&sensor, &ready)) return -1;
    if (!ready) return 0;
    if (vl53l8cx_get_ranging_data(&sensor, &result)) return -1;
    memcpy(distance, result.distance_mm, ZONES * sizeof(*distance));
    memcpy(status, result.target_status, ZONES * sizeof(*status));
    return 1;
}
