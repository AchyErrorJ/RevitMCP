using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Architecture; // Required for Room/RoomTag
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class RoomsRoute
    {
        // ---- HELPER: Create Single Room Logic ----
        private static object CreateRoomLogic(Document doc, JToken data)
        {
            try
            {
                string levelName = data["level_name"]?.ToString();
                JArray pointArr = (JArray)data["point"];
                string name = data["name"]?.ToString() ?? "Room";
                string number = data["number"]?.ToString();
                bool autoTag = data["auto_tag"] != null && (bool)data["auto_tag"];

                if (string.IsNullOrEmpty(levelName) || pointArr == null)
                    return new { status = "error", msg = "level_name and point required" };

                // 1. Get Level
                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null) return new { status = "error", msg = "Level not found" };

                // 2. Create Room (Requires UV point)
                double x = (double)pointArr[0];
                double y = (double)pointArr[1];
                UV uvPoint = new UV(x, y);

                Room room = doc.Create.NewRoom(level, uvPoint);
                if (room == null) return new { status = "error", msg = "Room creation returned null" };

                // 3. Set Parameters
                if (!string.IsNullOrEmpty(name))
                    room.get_Parameter(BuiltInParameter.ROOM_NAME)?.Set(name);

                if (!string.IsNullOrEmpty(number))
                    room.get_Parameter(BuiltInParameter.ROOM_NUMBER)?.Set(number);

                // 4. Auto-Tag
                string tagResult = "Skipped";
                if (autoTag)
                {
                    // Check if Tag Family exists
                    var tagCollector = new FilteredElementCollector(doc)
                        .OfClass(typeof(FamilySymbol))
                        .OfCategory(BuiltInCategory.OST_RoomTags);

                    if (tagCollector.GetElementCount() == 0)
                    {
                        tagResult = "WARNING: No Room Tag family loaded.";
                    }
                    else
                    {
                        try
                        {
                            // FIX: Use Level Elevation for Z to ensure visibility
                            double z = level.Elevation;
                            XYZ tagLoc = new XYZ(x, y, z);

                            // Revit 2019+ Signature
                            // Create(Document, ElementId viewId, Reference roomRef, XYZ point)
                            // Note: Some older APIs use a different signature. This targets modern Revit.
                            RoomTag tag = doc.Create.NewRoomTag(new LinkElementId(room.Id), new UV(x, y), doc.ActiveView.Id);

                            // NewRoomTag uses UV, but sometimes doesn't place exactly where we want in 3D space.
                            // If specific placement is needed, IndependentTag.Create (2018+) is often preferred for generic tags,
                            // but RoomTags have their own specific method 'NewRoomTag'.

                            if (tag != null) tagResult = $"Tagged (ID: {Utils.GetSafeId(tag)})";
                        }
                        catch (Exception tagEx)
                        {
                            tagResult = $"Tag Failed: {tagEx.Message}";
                        }
                    }
                }

                return new
                {
                    status = "success",
                    id = Utils.GetSafeId(room),
                    name = room.get_Parameter(BuiltInParameter.ROOM_NAME).AsString(),
                    number = room.get_Parameter(BuiltInParameter.ROOM_NUMBER).AsString(),
                    area = room.Area,
                    tag_status = tagResult
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", msg = ex.Message };
            }
        }

        // ---- ROUTE: Create Single Room ----
        public static string CreateRoom(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                object result = null;

                using (Transaction t = new Transaction(doc, "Create Room C#"))
                {
                    t.Start();
                    doc.Regenerate(); // Update wall boundaries
                    result = CreateRoomLogic(doc, data);
                    t.Commit();
                }
                return JsonConvert.SerializeObject(result);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Batch Create Rooms ----
        public static string CreateRoomsBatch(Document doc, string jsonPayload)
        {
            try
            {
                JArray items = JArray.Parse(jsonPayload);
                var results = new List<object>();

                using (Transaction t = new Transaction(doc, "Batch Rooms C#"))
                {
                    t.Start();
                    doc.Regenerate();

                    int index = 0;
                    foreach (JToken item in items)
                    {
                        var res = CreateRoomLogic(doc, item);
                        // Inject index for tracking
                        results.Add(new { index = index++, result = res });
                    }

                    t.Commit();
                }
                return JsonConvert.SerializeObject(new { status = "batch_complete", results = results });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}