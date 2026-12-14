/* SSD1306 128x64, address 0x3C. Page writes avoid a full framebuffer. */
#define OLED_ADDR (0x3Cu << 1)
static uint8_t display_ok;
static uint8_t page_data[129];

static void oled_send(uint8_t *buf, uint16_t n)
{
    if (display_ok && HAL_I2C_Master_Transmit(&hi2c1, OLED_ADDR, buf, n, 30) != HAL_OK)
        display_ok = 0; /* A missing display must not prevent acquisition. */
}

static void oled_page(unsigned page)
{
    uint8_t cmd[] = {0, (uint8_t)(0xB0u + page), 0x00, 0x10};
    oled_send(cmd, sizeof cmd);
    page_data[0] = 0x40;
    oled_send(page_data, sizeof page_data);
}

static void oled_init(void)
{
    uint8_t init[] = {0, 0xae,0xd5,0x80,0xa8,63,0xd3,0,0x40,0x8d,0x14,
        0x20,2,0xa1,0xc8,0xda,0x12,0x81,0x86,0xd9,0xf1,0xdb,0x40,0xa4,0xa6,0xaf};
    display_ok = HAL_I2C_IsDeviceReady(&hi2c1, OLED_ADDR, 2, 15) == HAL_OK;
    oled_send(init, sizeof init);
    for (unsigned page = 0; page < 8 && display_ok; ++page) oled_page(page);
}

static unsigned glyph(unsigned x, char c)
{
    static const char chars[]="0123456789ACDEHILMNOPRSTV+ ";
    static const uint8_t font[][5]={
        {62,65,65,65,62},{0,66,127,64,0},{98,81,73,73,70},{34,65,73,73,54},
        {24,20,18,127,16},{39,69,69,69,57},{62,73,73,73,50},{1,113,9,5,3},
        {54,73,73,73,54},{38,73,73,73,62},{126,9,9,9,126},{62,65,65,65,34},
        {127,65,65,34,28},{127,73,73,73,65},{127,8,8,8,127},{0,65,127,65,0},
        {127,64,64,64,64},{127,2,12,2,127},{127,4,8,16,127},{62,65,65,65,62},
        {127,9,9,9,6},{127,9,25,41,70},{38,73,73,73,50},{1,1,127,1,1},
        {31,32,64,32,31},{8,8,62,8,8},{0,0,0,0,0}};
    unsigned n=0;
    while(chars[n]&&chars[n]!=c)++n;
    if(!chars[n])--n;
    if (x + 6u <= sizeof page_data) {
        memcpy(page_data + x, font[n], 5);
        x += 6;
    }
    return x;
}

static void row(unsigned page, const char *label, unsigned value, const char *unit)
{
    if (!display_ok) return;
    memset(page_data, 0, sizeof page_data);
    unsigned x = 1;
    while (*label) x = glyph(x, *label++);
    for (unsigned scale = 100000; scale; scale /= 10)
        x = glyph(x, (char)('0' + value / scale % 10));
    while (*unit) x = glyph(x, *unit++);
    oled_page(page);
}
