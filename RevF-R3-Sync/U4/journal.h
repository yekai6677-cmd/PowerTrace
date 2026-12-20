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

static int valid_header(uint32_t slot, const uint32_t fields[8])
{
    return fields[0] == MAGIC && fields[1] != 0 && fields[1] == ~fields[2] &&
        sector(fields[1]) == sector(slot) && fields[3] >= 100 && fields[3] <= 12000;
}

static int read_header(uint32_t slot, uint32_t fields[8])
{
    return flash_io(3, sector(slot), (uint8_t *)fields, DATA_START);
}

static void journal_open(void)
{
    uint8_t op = 0x9f, id[3];
    select_nor(GPIO_PIN_SET);
    storage = transfer(&op, 1, id, 3, 1) && id[0] == 0xef && id[1] == 0x40 && id[2] == 0x16;
    if (!storage) return;
    for (unsigned i = 0; i < 1024; ++i) {
        uint32_t f[8];
        /* A missing response is not an empty slot. Never choose a write
         * cursor from a partial inventory (it could replace the latest ID). */
        if (!read_header(i, f) && !read_header(i, f)) {
            storage = 0;
            latest = cursor = 0;
            return;
        }
        if (valid_header(i, f) && f[1] > latest) latest = f[1];
    }
    cursor = latest;
}

/* Never erase a previously committed slot in anticipation of an event.
 * Accept a blank sector only after checking all bytes (including torn writes). */
#define SECTOR_BYTES 4096u
#define SCAN_CHUNK 8u
/* Single writer. Every event consumes this result, including failures.
 * 0..4095 partial, 4096 verified blank, >4096 dirty or read failed. */
static unsigned scanned;
static uint32_t pre_hits, pre_misses, erase_count, last_erase_ms, scan_errors;
static void scan_next_slot(void)
{
    if (scanned >= SECTOR_BYTES) return;
    uint32_t next = latest == UINT32_MAX ? 1u : latest + 1u;
    if (flash_io(3, sector(next) + scanned, page_buf, SCAN_CHUNK)) {
        unsigned i = 0;
        while (i < SCAN_CHUNK && page_buf[i] == 0xffu) ++i;
        if (i == SCAN_CHUNK) {
            scanned += SCAN_CHUNK;
            return;
        }
    } else ++scan_errors;
    scanned = SECTOR_BYTES + 1u;
}

static int prepare_slot(uint32_t base)
{
    unsigned checked = scanned;
    scanned = 0;
    if (mode == 'b') {
        if (checked == SECTOR_BYTES) {
            ++pre_hits;
            return 1;
        }
        ++pre_misses;
    }
    /* The only writer is this event. A valid partial scan covers exactly
     * [0,checked). Never cross the sector boundary on the final short read.
     * A dirty or failed precheck requires a full rescan. */
    /* At most one extra read per event. Never repeat an erase or program. */
    unsigned retried = 0;
    unsigned prefix = mode == 'b' && checked < SECTOR_BYTES ? checked : 0;
    for (unsigned off = prefix; off < SECTOR_BYTES; off += PAGE) {
        unsigned count = SECTOR_BYTES - off;
        if (count > PAGE) count = PAGE;
        if (!flash_io(3, base + off, page_buf, (uint16_t)count)) {
            ++scan_errors;
            if (retried) return 0;
            retried = 1;
            if (!flash_io(3, base + off, page_buf, (uint16_t)count)) {
                ++scan_errors;
                return 0;
            }
        }
        for (unsigned i = 0; i < count; ++i)
            if (page_buf[i] != 0xffu) {
                uint32_t start = HAL_GetTick();
                int ok = flash_io(0x20, base, NULL, 0);
                last_erase_ms = HAL_GetTick() - start;
                if (ok) ++erase_count;
                return ok;
            }
    }
    return 1;
}

/* CRC-32/ISO-HDLC over LE header bytes 0..19 (0..23 for CH2) and
 * the stored payload. Preserve the PT1 header and legacy sum. */
#define CRC_TAG 0x32435243u       /* Rev F R1, CH1 */
#define CRC_TAG_CH2 0x33435243u   /* CH2 includes the tag itself in the CRC */
/* R3 paired records extend the last payload page. CRC covers header bytes
 * 0..23, all 4000 waveform bytes, then edge and lag as little-endian u32. */
#define PAIR_CH1 0x34435243u
#define PAIR_CH2 0x35435243u
_Static_assert(sizeof(Link) == 8 && DATA_END % PAGE + sizeof(Link) <= PAGE &&
               DATA_END + sizeof(Link) <= SECTOR_BYTES, "R3 metadata must fit");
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
        unsigned bytes = count;
        if (last_link.edge && off + count == DATA_END) {
            memcpy(page_buf + count, &last_link, sizeof last_link);
            bytes += sizeof last_link;
        }
        if (!flash_io(2, base + off, page_buf, (uint16_t)bytes)) return 0;
        off += count;
    }
    /* Read back before committing. A failed write leaves no valid new header. */
    uint32_t f[8] = {MAGIC, latest, ~latest, limit, sum, CRC_TAG, 0, 0}, back[8];
    if (trigger_ch == 1) f[5] = CRC_TAG_CH2;
    if (last_link.edge) f[5] = trigger_ch ? PAIR_CH2 : PAIR_CH1;
    uint32_t crc = crc_update(~0u, (const uint8_t *)f, f[5] == CRC_TAG ? 20 : 24);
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
    if (last_link.edge) {
        if (!flash_io(3, base + DATA_END, page_buf, sizeof last_link) ||
            memcmp(page_buf, &last_link, sizeof last_link)) return 0;
        crc = crc_update(crc, page_buf, sizeof last_link);
    }
    f[6] = ~crc;
    f[7] = crc;
    /* Keep MAGIC erased until the tag, CRC and all other fields read back.
     * A partial first write cannot be accepted as a legacy CH1 record. */
    if (!flash_io(2, base + 4, (uint8_t *)(f + 1), DATA_START - 4) ||
        !flash_io(3, base + 4, (uint8_t *)(back + 1), DATA_START - 4) ||
        memcmp(f + 1, back + 1, DATA_START - 4)) return 0;
    return flash_io(2, base, (uint8_t *)f, 4) &&
        read_header(latest, back) && valid_header(latest, back) &&
        !memcmp(f, back, sizeof f);
}

static void transmit(int history, uint32_t limit)
{
    uint32_t f[8] = {0}, sum = 0, id = history ? cursor : latest;
    uint32_t crc = ~0u;
    int legacy = 0;
    Link link = {0, 0};
    if (!history) link = last_link;
    unsigned channel = trigger_ch + 1u;
    if (history) {
        if (!storage || !id || !read_header(id, f) || !valid_header(id, f) || id != f[1]) {
            text("EMPTY\n");
            return;
        }
        legacy = f[5] == ~0u && f[6] == ~0u && f[7] == ~0u;
        int paired = f[5] == PAIR_CH1 || f[5] == PAIR_CH2;
        channel = (f[5] == CRC_TAG_CH2 || f[5] == PAIR_CH2) ? 2u : 1u;
        if (!legacy && ((!paired && f[5] != CRC_TAG && f[5] != CRC_TAG_CH2) || f[6] != ~f[7])) {
            text("CORRUPT,0\n");
            return;
        }
        if (paired && (!flash_io(3, sector(id) + DATA_END, (uint8_t *)&link, sizeof link) ||
                       !link.edge || link.lag >= 10u)) {
            text("CORRUPT,0\n");
            return;
        }
        crc = crc_update(crc, (const uint8_t *)f, f[5] == CRC_TAG ? 20 : 24);
        limit = f[3];
    }
    text("TRIG,"); number(id); put_byte(','); number(channel); put_byte('\n');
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
    if (history && link.edge) crc = crc_update(crc, (const uint8_t *)&link, sizeof link);
    int bad = history && (sum != f[4] || (!legacy && ~crc != f[6]));
    text(bad ? "CORRUPT," : "END,");
    number(sum); put_byte('\n');
    if (!bad) emit_link(id, link);
    flush();
}
