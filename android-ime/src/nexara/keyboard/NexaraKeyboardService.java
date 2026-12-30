package com.nexara.keyboard;

import android.inputmethodservice.InputMethodService;
import android.graphics.Typeface;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.View;
import android.view.Gravity;
import android.view.inputmethod.InputConnection;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.GridLayout;
import android.widget.TextView;
import android.util.TypedValue;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class NexaraKeyboardService extends InputMethodService {

    private JSONObject layoutData;
    private JSONArray categories;
    private Typeface nexaraFont;
    private LinearLayout keyboardRoot;
    private LinearLayout categoryBar;
    private GridLayout glyphGrid;
    private String currentCategory = "uppercase";

    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    @Override
    public void onCreate() {
        super.onCreate();

        try {
            InputStream input = getAssets().open("keyboard_layout.json");
            byte[] bytes = new byte[input.available()];
            input.read(bytes);
            input.close();

            layoutData = new JSONObject(
                new String(bytes, StandardCharsets.UTF_8)
            );

            categories = layoutData.getJSONArray("categories");
            nexaraFont = Typeface.createFromAsset(
                getAssets(), "NEXARA-Regular.ttf"
            );

        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    @Override
    public View onCreateInputView() {
        keyboardRoot = new LinearLayout(this);
        keyboardRoot.setOrientation(LinearLayout.VERTICAL);
        keyboardRoot.setPadding(dp(4), dp(4), dp(4), dp(4));
        keyboardRoot.setBackgroundColor(Color.rgb(28, 30, 38));

        categoryBar = new LinearLayout(this);
        categoryBar.setOrientation(LinearLayout.HORIZONTAL);

        ScrollView categoryScroll = new ScrollView(this);
        categoryScroll.setHorizontalScrollBarEnabled(false);
        categoryScroll.setFillViewport(false);
        categoryScroll.addView(categoryBar);

        keyboardRoot.addView(categoryScroll,
            new LinearLayout.LayoutParams(
                -1, dp(48)
            )
        );

        ScrollView glyphScroll = new ScrollView(this);
        glyphGrid = new GridLayout(this);
        glyphGrid.setColumnCount(5);
        glyphGrid.setPadding(dp(2), dp(4), dp(2), dp(4));

        glyphScroll.addView(glyphGrid);

        keyboardRoot.addView(glyphScroll,
            new LinearLayout.LayoutParams(
                -1, 0, 1
            )
        );

        LinearLayout controls = new LinearLayout(this);
        controls.setOrientation(LinearLayout.HORIZONTAL);
        controls.addView(makeControl("SPASI", "space"), new LinearLayout.LayoutParams(0, dp(46), 2));
        controls.addView(makeControl("HAPUS", "delete"), new LinearLayout.LayoutParams(0, dp(46), 1));
        controls.addView(makeControl("ENTER", "enter"), new LinearLayout.LayoutParams(0, dp(46), 1));

        keyboardRoot.addView(controls);

        buildCategories();
        showCategory(currentCategory);

        return keyboardRoot;
    }

    private TextView makeButton(String label, int height) {
        TextView button = new TextView(this);
        button.setText(label);
        button.setTextColor(Color.WHITE);
        button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        button.setGravity(Gravity.CENTER);
        button.setBackground(makeBackground(Color.rgb(54, 58, 72)));
        button.setPadding(dp(6), dp(4), dp(6), dp(4));

        return button;
    }

    private GradientDrawable makeBackground(int color) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(7));
        bg.setStroke(dp(1), Color.rgb(85, 90, 108));
        return bg;
    }

    private void buildCategories() {
        categoryBar.removeAllViews();

        try {
            for (int i = 0; i < categories.length(); i++) {
                JSONObject category = categories.getJSONObject(i);
                String id = category.getString("id");

                TextView button = makeButton(categoryLabel(id), dp(42));
                LinearLayout.LayoutParams params =
                    new LinearLayout.LayoutParams(-2, dp(42));
                params.setMargins(dp(2), dp(2), dp(2), dp(2));

                button.setOnClickListener(v -> showCategory(id));
                categoryBar.addView(button, params);
            }
        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    private String categoryLabel(String id) {
        switch (id) {
            case "uppercase": return "ABC";
            case "lowercase": return "abc";
            case "digit": return "123";
            case "punctuation": return "TANDA";
            case "mathematics": return "MAT";
            case "logic": return "LOG";
            case "programming": return "KODE";
            case "control": return "CTRL";
            default: return id;
        }
    }

    private void showCategory(String id) {
        currentCategory = id;
        glyphGrid.removeAllViews();

        try {
            for (int i = 0; i < categories.length(); i++) {
                JSONObject category = categories.getJSONObject(i);

                if (!category.getString("id").equals(id)) {
                    continue;
                }

                JSONArray keys = category.getJSONArray("keys");

                for (int j = 0; j < keys.length(); j++) {
                    JSONObject key = keys.getJSONObject(j);
                    String glyph = key.getString("glyph");
                    String name = key.getString("name");
                    String pronunciation = key.getString("pronunciation");

                    TextView button = new TextView(this);
                    button.setText(glyph);
                    button.setTypeface(nexaraFont);
                    button.setTextColor(Color.WHITE);
                    button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 29);
                    button.setGravity(Gravity.CENTER);
                    button.setContentDescription(
                        name + ", " + pronunciation
                    );
                    button.setBackground(
                        makeBackground(Color.rgb(48, 52, 66))
                    );

                    GridLayout.LayoutParams params =
                        new GridLayout.LayoutParams();
                    params.width = 0;
                    params.height = dp(58);
                    params.columnSpec = GridLayout.spec(
                        GridLayout.UNDEFINED, 1f
                    );
                    params.setMargins(dp(2), dp(2), dp(2), dp(2));

                    button.setOnClickListener(v -> insertText(glyph));
                    glyphGrid.addView(button, params);
                }
            }
        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    private TextView makeControl(String label, String action) {
        TextView button = makeButton(label, dp(46));
        button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);

        button.setOnClickListener(v -> {
            if (action.equals("space")) {
                insertText(" ");
            } else if (action.equals("enter")) {
                insertText("\n");
            } else if (action.equals("delete")) {
                InputConnection connection = getCurrentInputConnection();
                if (connection != null) {
                    connection.deleteSurroundingText(1, 0);
                }
            }
        });

        return button;
    }

    private void insertText(String value) {
        InputConnection connection = getCurrentInputConnection();
        if (connection != null) {
            connection.commitText(value, 1);
        }
    }
}
