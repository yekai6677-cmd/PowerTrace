/* W25Q32: 1024 sectors. Keep PT1 little-endian records readable across revisions.
 * Offset 0: magic, seq, ~seq, limit, sum. Data starts at 32. Header is written last. */
#define MAGIC 0x50543102u
#define PAGE 256u
#define DATA_START 32u
#define DATA_END (DATA_START + 2u * POINTS * CHANNELS)
static uint8_t page_buf[PAGE];
static uint32_t latest, cursor;
static int storage;

static uint32_t sector(uint32_t id) { return (id & 1023u) << 12; }

static void select_nor(GPIO_PinState level)
{
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port, FLASH_CS_Pin, level);
}

static int transfer(uint8_t *cmd, uint16_t size, uint8_t *data, uint16_t count, int read)
{
    select_nor(GPIO_PIN_RESET);
    HAL_StatusTypeDef status = HAL_SPI_Transmit(&hspi1, cmd, size, 10);
    if (status == HAL_OK && count) {
        if (read) {
            memset(data, 0xff, count);
            status = HAL_SPI_Receive(&hspi1, data, count, 20);
        } else {
            status = HAL_SPI_Transmit(&hspi1, data, count, 20);
        }
    }
    select_nor(GPIO_PIN_SET);
    return status == HAL_OK;
}

static int flash_io(uint8_t op, uint32_t a, uint8_t *bytes, uint16_t count)
{
    uint8_t cmd[] = {op, (uint8_t)(a >> 16), (uint8_t)(a >> 8), (uint8_t)a};
    if (op == 3) return transfer(cmd, sizeof cmd, bytes, count, 1);
    uint8_t enable = 6, status = 5, sr;
    if (!transfer(&enable, 1, NULL, 0, 0) ||
        !transfer(&status, 1, &sr, 1, 1) || !(sr & 2u) ||
        !transfer(cmd, sizeof cmd, bytes, count, 0)) return 0;
    uint32_t start = HAL_GetTick();
    do {
        if (!transfer(&status, 1, &sr, 1, 1)) return 0;
        if (!(sr & 1u)) return 1;
    } while (HAL_GetTick() - start < 800u);
    return 0;
}

static int header(uint32_t slot, uint32_t fields[8])
{
    return flash_io(3, sector(slot), (uint8_t *)fields, DATA_START) &&
        fields[0] == MAGIC && fields[1] != 0 && fields[1] == ~fields[2] &&
        sector(fields[1]) == sector(slot) && fields[3] >= 100 && fields[3] <= 12000;
}

static void journal_open(void)
{
    uint8_t op = 0x9f, id[3];
    select_nor(GPIO_PIN_SET);
    storage = transfer(&op, 1, id, 3, 1) && id[0] == 0xef && id[1] == 0x40 && id[2] == 0x16;
    if (!storage) return;
    for (unsigned i = 0; i < 1024; ++i) {
        uint32_t f[8];
        if (header(i, f) && f[1] > latest) latest = f[1];
    }
    cursor = latest;
}

/* Never erase a previously committed slot in anticipation of an event.
 * Accept a blank sector only after checking all bytes (including torn writes). */
static int prepare_slot(uint32_t base)
{
    for (unsigned off = 0; off < 4096u; off += PAGE) {
        if (!flash_io(3, base + off, page_buf, PAGE)) return 0;
        for (unsigned i = 0; i < PAGE; ++i)
            if (page_buf[i] != 0xffu) return flash_io(0x20, base, NULL, 0);
    }
    return 1;
}

/* Reflected CRC-32/ISO-HDLC, computed over LE header bytes 0..19 and
 * the stored payload. Preserve the PT1 header and legacy sum. */
#define CRC_TAG 0x32435243u
static uint32_t crc_update(uint32_t crc, const uint8_t *data, unsigned n)
{
    static const uint32_t lut[16] = {
        0,0x1db71064u,0x3b6e20c8u,0x26d930acu,
        0x76dc4190u,0x6b6b51f4u,0x4db26158u,0x5005713cu,
        0xedb88320u,0xf00f9344u,0xd6d6a3e8u,0xcb61b38cu,
        0x9b64c2b0u,0x86d3d2d4u,0xa00ae278u,0xbdbdf21cu
    };
    while (n--) {
        crc ^= *data++;
        crc = (crc >> 4) ^ lut[crc & 15u];
        crc = (crc >> 4) ^ lut[crc & 15u];
    }
    return crc;
}

static int journal_write(uint32_t limit)
{
    uint32_t base = sector(latest), sum = 0;
    if (!prepare_slot(base)) return 0;
    for (unsigned off = DATA_START; off < DATA_END;) {
        unsigned count = PAGE - off % PAGE;
        if (count > DATA_END - off) count = DATA_END - off;
        for (unsigned j = 0; j < count; j += 2) {
            unsigned x = sample((off + j - DATA_START) / 2u);
            page_buf[j] = (uint8_t)x;
            page_buf[j + 1] = (uint8_t)(x >> 8);
            sum += x;
        }
        if (!flash_io(2, base + off, page_buf, (uint16_t)count)) return 0;
        off += count;
    }
    /* Read back before committing. A failed write leaves no valid new header. */
    uint32_t f[8] = {MAGIC, latest, ~latest, limit, sum, CRC_TAG, 0, 0}, back[8];
    uint32_t crc = crc_update(~0u, (const uint8_t *)f, 20);
    for (unsigned off = DATA_START; off < DATA_END; off += PAGE) {
        unsigned count = DATA_END - off;
        if (count > PAGE) count = PAGE;
        if (!flash_io(3, base + off, page_buf, (uint16_t)count)) return 0;
        for (unsigned j = 0; j < count; j += 2) {
            unsigned got = page_buf[j] | ((unsigned)page_buf[j + 1] << 8);
            if (got != sample((off + j - DATA_START) / 2u)) return 0;
        }
        crc = crc_update(crc, page_buf, count);
    }
    f[6] = ~crc;
    f[7] = crc;
    return flash_io(2, base, (uint8_t *)f, sizeof f) &&
        header(latest, back) && !memcmp(f, back, sizeof f);
}

static void transmit(int history, uint32_t limit)
{
    uint32_t f[8] = {0}, sum = 0, id = history ? cursor : latest;
    uint32_t crc = ~0u;
    int legacy = 0;
    if (history) {
        if (!storage || !id || !header(id, f) || id != f[1]) {
            text("EMPTY\n");
            return;
        }
        legacy = f[5] == ~0u && f[6] == ~0u && f[7] == ~0u;
        if (!legacy && (f[5] != CRC_TAG || f[6] != ~f[7])) {
            text("CORRUPT,0\n");
            return;
        }
        crc = crc_update(crc, (const uint8_t *)f, 20);
        limit = f[3];
    }
    text("PT1,"); number(id); text(",2,"); number(limit); text(",10000,200,1000\n");
    for (unsigned i = 0; i < POINTS * CHANNELS; ++i) {
        unsigned x;
        if (history) {
            unsigned j = (i * 2u) % PAGE;
            if (!j) {
                unsigned bytes = (POINTS * CHANNELS - i) * 2u;
                if (bytes > PAGE) bytes = PAGE;
                if (!flash_io(3, sector(id) + DATA_START + i * 2u, page_buf, (uint16_t)bytes)) {
                    text("CORRUPT,0\n");
                    return;
                }
                if (!legacy) crc = crc_update(crc, page_buf, bytes);
            }
            x = page_buf[j] | ((uint32_t)page_buf[j + 1] << 8);
        } else {
            x = sample(i);
        }
        sum += x;
        number(x);
        put_byte((i & 1u) ? '\n' : ',');
    }
    text(history && (sum != f[4] || (!legacy && ~crc != f[6])) ? "CORRUPT," : "END,");
    number(sum); put_byte('\n'); flush();
}
