/* Paint the same startup image before LightDM starts the user session. */
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    Display *d = XOpenDisplay(NULL);
    if (!d) return 1;
    int s = DefaultScreen(d), w = DisplayWidth(d,s), h = DisplayHeight(d,s);
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 1;
    unsigned char *pixels = malloc(1440u*3120u*4u);
    if (!pixels || fread(pixels,4,1440u*3120u,f) != 1440u*3120u) return 1;
    fclose(f);
    XImage *im = XCreateImage(d,DefaultVisual(d,s),DefaultDepth(d,s),ZPixmap,
                             0,NULL,w,h,32,0);
    if (!im || !(im->data = calloc(h,im->bytes_per_line))) return 1;
    for (int y=0;y<h;y++) for (int x=0;x<w;x++) {
        unsigned char *p = pixels + ((size_t)(y*3120/h)*1440+x*1440/w)*4;
        XPutPixel(im,x,y,((unsigned long)p[2]<<16)|(p[1]<<8)|p[0]);
    }
    Window root = RootWindow(d,s);
    Pixmap pix = XCreatePixmap(d,root,w,h,DefaultDepth(d,s));
    GC gc = XCreateGC(d,pix,0,NULL);
    XPutImage(d,pix,gc,im,0,0,0,0,w,h);
    XSetWindowBackgroundPixmap(d,root,pix);
    XClearWindow(d,root);
    XSetCloseDownMode(d,RetainPermanent);
    XSync(d,False);
    XDestroyImage(im); free(pixels); XFreeGC(d,gc); XCloseDisplay(d);
    return 0;
}
