# XML scene and preset compatibility

Choose Projects → Import XML, press Ctrl + Shift + I or drop an XML file into the editor. Review the warnings before accepting. Save the result as a new .mforge file. The XML stays unchanged.

* Open creates an editable composition using source dimensions and frame rate.
* Insert adds layers at the playhead, converts frame times and scales positions to fit. The project can grow to include the new clips.
* Apply appends compatible effects from one chosen source layer to the selected visual clip and stretches effect key times to the destination clip. It leaves existing effects in place.

The reader accepts UTF-8 scene, project, preset, effects and effect roots up to 16 MiB. DTDs and entity declarations are rejected. See examples/Arrival.xml for a working scene. Times are milliseconds, key times are normalized and cubicBezier takes four coordinates. Basic shapes, straight M/L/Z paths, simple text, transforms, some gradients and mapped numeric effect parameters can convert. For an effect-only file try the following.

```xml
<effects><effect id="gaussian"><property name="radius" value="12"/></effect></effects>
```

Place media next to the XML with matching filenames. Mobile content links cannot be fetched. Missing sources become hidden layers. Right-click the track and choose Replace media to attach a local file. Check trim points after relinking. Import fonts separately.

Nested scenes, cameras, parenting, complex vector geometry, some fill and blend settings, rich text, time mapping and proprietary parameters may be skipped or approximated. The report highlights known conversion issues but does not detect every difference. Some unknown shapes become rectangles. Multiple layers can obscure each other. Review keyframe timing, color and effect settings before export.
