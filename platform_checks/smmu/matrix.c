#include <stddef.h>
#include <stdint.h>

int venus_smmu_position(const uint8_t *, size_t, const uint8_t *, size_t, size_t);

static const struct sample {
    size_t dlen, alen, count;
    uint8_t dt[1176], acpi[653];
    int expected[71];
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t dt[1178], acpi[655];
    uint8_t *d = dt+1, *a = acpi+1;
    for (unsigned k = 0; k < 2; ++k) {
        const struct sample *r = rows+k;
        size_t n = r->dlen, m = r->alen;
        for (size_t j = 0; j < n; ++j)
            d[j] = r->dt[j];
        for (size_t j = 0; j < m; ++j)
            a[j] = r->acpi[j];
        if (venus_smmu_position(NULL,n,a,m,0) != -1 ||
            venus_smmu_position(d,n,NULL,m,0) != -1 ||
            venus_smmu_position(d,n,a,m,r->count) != -1 ||
            venus_smmu_position(d,n,a,m,SIZE_MAX) != -1 ||
            venus_smmu_position(d,n,a,rows[1-k].alen,0) != -1)
            return 1;
        for (size_t j = 0; j <= n+1; ++j)
            if (j != n && venus_smmu_position(d,j,a,m,0) != -1)
                return 1;
        for (size_t j = 0; j <= m+1; ++j)
            if (j != m && venus_smmu_position(d,n,a,j,0) != -1)
                return 1;
        for (size_t j = 0; j < r->count; ++j) {
            if (venus_smmu_position(d,n,a,m,j) != r->expected[j])
                return 2;
            a[15+9*j] = 1;
            int v = r->expected[j];
            if (venus_smmu_position(d,n,a,m,j) != (v < 0 ? v : v-256))
                return 3;
            a[15+9*j] = 3;
        }
        /* Corrupt every fixed byte, including the last descriptor. */
        for (size_t j = 0; j < m; ++j) {
            if (j >= 12 && j < m-2 && (j-12)%9 >= 5)
                continue;
            unsigned mask = (j >= 12 && j < m-2 && (j-12)%9 == 3) ? 2u : 0u;
            for (unsigned b = 1; b <= 128; b *= 2) {
                if (b == mask)
                    continue;
                a[j] ^= (uint8_t)b;
                if (venus_smmu_position(d,n,a,m,0) != -1)
                    return 11;
                a[j] ^= (uint8_t)b;
            }
        }
        for (size_t j = 0; j < n; ++j) {
            if (j%12 >= 4 && j%12 < 8)
                continue;
            for (unsigned b = 1; b <= 128; b *= 2) {
                d[j] ^= (uint8_t)b;
                if (venus_smmu_position(d,n,a,m,0) != -1)
                    return 12;
                d[j] ^= (uint8_t)b;
            }
        }
        for (size_t j = 0; j < 12; ++j) {
            uint8_t t = d[24+j];
            d[24+j] = d[36+j];
            d[36+j] = t;
        }
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 13;
        for (size_t j = 24; j < 48; ++j)
            d[j] = r->dt[j];
        for (size_t j = 0; j < 9; ++j) {
            uint8_t t = a[12+j];
            a[12+j] = a[21+j];
            a[21+j] = t;
        }
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 13;
        for (size_t j = 12; j < 30; ++j)
            a[j] = r->acpi[j];
        /* A matching global is outside the context vector. */
        unsigned global = (k ? 705 : 97);
        a[17] = (uint8_t)global;
        a[18] = (uint8_t)(global >> 8);
        if (venus_smmu_position(d,n,a,m,0) != -2)
            return 6;
        a[17] = 32;
        a[18] = 0;
        if (venus_smmu_position(d,n,a,m,0) != -2)
            return 7;
        a[17] = 31;
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 7;
        a[17] = r->acpi[17];
        a[18] = r->acpi[18];
        a[m-6] = 251;
        a[m-5] = 3;
        if (venus_smmu_position(d,n,a,m,r->count-1) != -2)
            return 8;
        a[m-6] = 252;
        if (venus_smmu_position(d,n,a,m,r->count-1) != -1)
            return 8;
        a[m-6] = 251;
        d[n-6] = 3;
        d[n-5] = 219;
        if (venus_smmu_position(d,n,a,m,r->count-1) != 256+(int)(n/12)-3)
            return 9;
        d[n-5] = 220;
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 9;
        d[n-5] = 219;
        d[n-1] = 1;
        if (venus_smmu_position(d,n,a,m,r->count-1) != (int)(n/12)-3)
            return 10;
        d[n-6] = r->dt[n-6];
        d[n-5] = r->dt[n-5];
        a[m-6] = r->acpi[m-6];
        a[m-5] = r->acpi[m-5];
        d[n-1] = 0;
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 4;
        d[n-1] = 4;
        a[m-7] = 2;
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 4;
        a[m-7] = 1;
        for (unsigned j = 0; j < 4; ++j)
            d[n-8+j] = d[n-20+j];
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 5;
        for (unsigned j = 0; j < 4; ++j) {
            d[n-8+j] = r->dt[n-8+j];
            a[m-6+j] = a[m-15+j];
        }
        if (venus_smmu_position(d,n,a,m,0) != -1)
            return 5;
    }
    return 0;
}
